import os
import uuid

from fastapi import UploadFile
from sqlalchemy.orm import Session

from app.config import settings
from app.models.claim import Claim, ClaimDocument, ClaimStatus, VerificationStatus
from app.utils.audit import log_action
from app.utils.exceptions import BadRequestException, NotFoundException

ALLOWED_EXTENSIONS = {ext.strip().lower() for ext in settings.ALLOWED_EXTENSIONS.split(",")}


def upload_document(db: Session, claim_id: int, document_type, file: UploadFile, current_user):
    claim = db.get(Claim, claim_id)
    if not claim:
        raise NotFoundException("Claim not found")
    if claim.status in (ClaimStatus.APPROVED, ClaimStatus.REJECTED, ClaimStatus.SETTLED):
        raise BadRequestException(f"Cannot add documents to a claim in status {claim.status.value}")

    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise BadRequestException(f"File type '{ext}' is not allowed. Allowed types: {sorted(ALLOWED_EXTENSIONS)}")

    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    stored_name = f"{claim.claim_number}_{uuid.uuid4().hex[:8]}{ext}"
    stored_path = os.path.join(settings.UPLOAD_DIR, stored_name)

    contents = file.file.read()
    with open(stored_path, "wb") as out:
        out.write(contents)

    document = ClaimDocument(
        claim_id=claim.id,
        document_type=document_type,
        file_name=file.filename,
        file_path=stored_path,
        verification_status=VerificationStatus.PENDING,
    )
    db.add(document)
    db.commit()
    db.refresh(document)
    log_action(db, current_user.id, "UPLOAD", "ClaimDocument", document.id, f"claim_id={claim_id}")
    return document


def list_documents(db: Session, claim_id: int):
    claim = db.get(Claim, claim_id)
    if not claim:
        raise NotFoundException("Claim not found")
    return db.query(ClaimDocument).filter(ClaimDocument.claim_id == claim_id).all()


def verify_document(db: Session, document_id: int, verification_status: VerificationStatus, current_user, background_tasks):
    from app.services.notification_service import notify

    document = db.get(ClaimDocument, document_id)
    if not document:
        raise NotFoundException("Document not found")

    document.verification_status = verification_status
    db.commit()
    db.refresh(document)

    claim = db.get(Claim, document.claim_id)
    if verification_status == VerificationStatus.REJECTED and claim.status == ClaimStatus.UNDER_REVIEW:
        claim.status = ClaimStatus.DOCUMENTS_REQUIRED
        db.commit()
        notify(
            background_tasks, "DOCUMENTS_REQUIRED",
            f"A document on claim {claim.claim_number} was rejected; please re-upload valid documents.",
            customer_id=claim.customer_id,
        )

    log_action(db, current_user.id, "VERIFY", "ClaimDocument", document_id, f"status={verification_status.value}")
    return document
