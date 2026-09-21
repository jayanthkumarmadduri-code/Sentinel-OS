from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.schemas.health import DatabaseStatus, HealthResponse, HealthStatus

logger = get_logger(__name__)


class HealthService:
    """Service for system health checks."""

    @staticmethod
    def check_database(db: Session) -> DatabaseStatus:
        try:
            db.execute(text("SELECT 1"))
            return DatabaseStatus.CONNECTED
        except SQLAlchemyError:
            logger.exception("Database health check failed")
            return DatabaseStatus.DISCONNECTED

    @classmethod
    def get_health(cls, db: Session) -> HealthResponse:
        database_status = cls.check_database(db)

        if database_status == DatabaseStatus.CONNECTED:
            status = HealthStatus.HEALTHY
        else:
            status = HealthStatus.UNHEALTHY

        return HealthResponse(status=status, database=database_status)
