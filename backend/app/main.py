from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime

from app.api.uploads import router as uploads_router
from app.api.health import router as health_router
from app.database import SessionLocal
from app.models.job import Job

app = FastAPI(title="Image Catalog Backend")

# ✅ Proper CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",        # Vite dev server
        "http://localhost:3000",        # Optional React dev
        "http://13.53.192.251",         # Production access
        "http://13.53.192.251:3000"     # If frontend served from same IP
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(uploads_router)
app.include_router(health_router)


@app.on_event("startup")
def startup_event():
    print(f"🚀 Backend started at {datetime.utcnow()}")
