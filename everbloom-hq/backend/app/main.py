"""Everbloom HQ FastAPI backend.

Bound to localhost only. Serves the AI agent management API for the React
dashboard and the three agent adapters (pi, omp, hermes).
"""
import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import init_db
from .models import seed
from . import logger  # noqa: F401  (ensure logger module is imported)
from .routes import org, agents, run, sessions, projects, tasks, approvals, logs, usage, heartbeat

app = FastAPI(title="Everbloom HQ", version="1.0.0")

# CORS: localhost only (React dev server on 5173, plus same-origin).
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173", "http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)

app.include_router(org.router)
app.include_router(agents.router)
app.include_router(run.router)
app.include_router(sessions.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(approvals.router)
app.include_router(logs.router)
app.include_router(usage.router)
app.include_router(heartbeat.router)


@app.on_event("startup")
def _startup():
    init_db()
    seed()


@app.get("/")
def root():
    return {"name": "Everbloom HQ", "status": "ok", "message": "One Organization. Multiple Agents. One Everlasting Bloom."}


@app.get("/api/health")
def health():
    return {"status": "ok"}
