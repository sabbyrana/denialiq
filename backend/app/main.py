from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.workflow import router as workflow_router
from app.api.routes.auth import router as auth_router
from app.api.routes.claims import router as claims_router
from app.api.routes.documents import router as documents_router
from app.api.routes.claim_conversion import router as conversion_router
from app.api.routes.resolutions import router as resolution_router
from app.api.routes.appeals import router as appeals_router
from app.api.routes.evidence_validations import router as evidence_validations_router


app = FastAPI(
    title="DenialIQ API",
    description="AI-powered healthcare insurance denial management platform",
    version="0.3.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(claims_router)
app.include_router(documents_router)
app.include_router(conversion_router)
app.include_router(resolution_router)
app.include_router(appeals_router)
app.include_router(evidence_validations_router)
app.include_router(workflow_router)
app.include_router(auth_router)


@app.get("/")
def home():
    return {
        "message": "Welcome to DenialIQ API",
        "application": "DenialIQ",
        "status": "running",
        "version": "0.3.0",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "DenialIQ",
        "version": "0.3.0",
    }
