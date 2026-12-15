import os
from fastapi.middleware.cors import CORSMiddleware
from fastapi import FastAPI
from sqlalchemy import text

from app.db import engine, enable_pgvector

app = FastAPI(title="PadhAI API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:3000").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup():
    enable_pgvector()


@app.get("/api/health")
def health():
    """Quick check that the server is running."""
    return {"status": "ok", "app": "PadhAI"}


@app.get("/api/health/db")
def health_db():
    """Checks the database connection and that pgvector is on."""
    with engine.connect() as conn:
        version = conn.execute(text("SHOW server_version")).scalar()
        vector = conn.execute(text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")).scalar()
    return {"database": "connected", "postgres": version, "pgvector": vector}