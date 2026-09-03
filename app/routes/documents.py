from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.claim import DocumentType
from app.models.user import UserRole
from app.schemas.claim import ClaimDocumentOut, DocumentVerifyRequest
from app.services import document_service
from app.utils.deps import get_current_user, require_roles

router = APIRouter(tags=["Claim Documents"])


@router.post("/claims/{claim_id}/documents", response_model=ClaimDocumentOut, status_code=201)
def upload_document(
    claim_id: int,
    document_type: DocumentType = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.CUSTOMER, UserRole.AGENT, UserRole.SUPER_ADMIN)),
):
    return document_service.upload_document(db, claim_id, document_type, file, current_user)


@router.get("/claims/{claim_id}/documents", response_model=list[ClaimDocumentOut])
def list_documents(claim_id: int, db: Session = Depends(get_db), current_user=Depends(get_current_user)):
    return document_service.list_documents(db, claim_id)


@router.put("/documents/{document_id}/verify", response_model=ClaimDocumentOut)
def verify_document(
    document_id: int,
    data: DocumentVerifyRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user=Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.CLAIMS_OFFICER)),
):
    return document_service.verify_document(db, document_id, data.verification_status, current_user, background_tasks)
