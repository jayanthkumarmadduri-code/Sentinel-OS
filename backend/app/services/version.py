from app.core.config import settings
from app.schemas.version import VersionResponse


class VersionService:
    """Service for application version information."""

    @staticmethod
    def get_version() -> VersionResponse:
        environment = "development" if settings.DEBUG else "production"
        return VersionResponse(
            name=settings.APP_NAME,
            version=settings.APP_VERSION,
            environment=environment,
        )
