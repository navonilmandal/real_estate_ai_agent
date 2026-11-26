import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from app.db.database import init_db
from app.api.chat import router as chat_router
from app.api.booking import router as booking_router
from app.api.leads import router as leads_router
from app.api.analytics import router as analytics_router
from app.api.auth import router as auth_router
from app.api.admin import router as admin_router
from app.api.voice import router as voice_router
from app.api.lead_prediction import router as lead_prediction_router
from app.api.outcomes import router as outcomes_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Northstar Homes AI Sales Agent",
    description="Production-style RAG & Agentic AI Sales Assistant for Northstar One property",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for local development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Northstar Homes AI Sales Agent",
        "version": "1.0.0"
    }


# Include API Routers
app.include_router(chat_router)
app.include_router(booking_router)
app.include_router(leads_router)
app.include_router(analytics_router)
app.include_router(auth_router)
app.include_router(admin_router)
app.include_router(lead_prediction_router)
app.include_router(outcomes_router)
app.include_router(voice_router)

# Mount Static Frontend
frontend_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "frontend")
if os.path.exists(frontend_dir):
    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")
