from fastapi import APIRouter

from app.schemas.version import VersionResponse
from app.services.version import VersionService

router = APIRouter(tags=["Version"])


@router.get("/version", response_model=VersionResponse)
def get_version() -> VersionResponse:
    return VersionService.get_version()
