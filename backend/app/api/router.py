from fastapi import APIRouter

from app.api.routes import ai, auth, memory, sentinel, users, vision, voice
from app.api.routes import voice_session, computer, workflow
from app.api.routes import audit, permissions

api_router = APIRouter()
api_router.include_router(ai.router)
api_router.include_router(auth.router)
api_router.include_router(memory.router)
api_router.include_router(sentinel.router)
api_router.include_router(users.router)
api_router.include_router(vision.router)
api_router.include_router(voice.router)
api_router.include_router(voice_session.router)
api_router.include_router(computer.router)
api_router.include_router(workflow.router)
api_router.include_router(audit.router)
api_router.include_router(permissions.router)

__all__ = ["api_router"]
