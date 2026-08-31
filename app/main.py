from fastapi import FastAPI, Request
from app.config import settings
from app.database import Base,engine
from app.routes import auth


Base.metadata.create_all(bind=engine)


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0"
)

app.include_router(auth.router)

# for router in (
#     auth.router
# ):
#     app.include_router(router, prefix=settings.API_V1_PREFIX)

@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "app": settings.APP_NAME, "docs": "/docs", "api_prefix": settings.API_V1_PREFIX}

