from sqlalchemy.orm import Session

from app.audit.service import EVENT_LOGIN_FAILURE, EVENT_LOGIN_SUCCESS, AuditService
from app.core.logging import get_logger
from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import User
from app.schemas.auth import CurrentUserResponse, TokenResponse

logger = get_logger(__name__)


class AuthService:
    """Authentication and current-user operations."""

    @staticmethod
    def authenticate(db: Session, username: str, password: str) -> User | None:
        user = db.query(User).filter(User.username == username).first()
        if user is None or not user.is_active:
            return None
        if not verify_password(password, user.hashed_password):
            return None
        return user

    @classmethod
    def login(cls, db: Session, username: str, password: str) -> TokenResponse | None:
        user = cls.authenticate(db, username, password)
        if user is None:
            # Audit without credentials: never record the attempted password.
            AuditService.record_event_detached(
                EVENT_LOGIN_FAILURE,
                success=False,
                error="Invalid credentials or inactive user",
                details={"username_attempted": username[:64]},
            )
            return None

        AuditService.record_event(
            db,
            EVENT_LOGIN_SUCCESS,
            user_id=user.id,
            resource_type="user",
            resource_id=str(user.id),
            success=True,
        )
        # The audit event is flushed (not committed) by record_event; commit
        # here so it survives the request-scoped session teardown.
        try:
            db.commit()
        except Exception:
            logger.exception("Failed to persist login audit event")
        return TokenResponse(access_token=create_access_token(str(user.id)))

    @staticmethod
    def get_user_by_id(db: Session, user_id: int) -> User | None:
        return db.query(User).filter(User.id == user_id).first()

    @staticmethod
    def to_current_user(user: User) -> CurrentUserResponse:
        return CurrentUserResponse(
            id=user.id,
            username=user.username,
            email=user.email,
            is_active=user.is_active,
        )

    @staticmethod
    def ensure_default_user(db: Session, username: str, password: str) -> None:
        existing = db.query(User).filter(User.username == username).first()
        if existing is not None:
            return
        db.add(
            User(
                username=username,
                email=None,
                hashed_password=hash_password(password),
                is_active=True,
            )
        )
        db.commit()
