from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.user import User
from app.schemas.user import UserCreate, UserResponse


class UsersService:
    """User listing and creation."""

    @staticmethod
    def list_users(db: Session) -> list[UserResponse]:
        users = db.query(User).order_by(User.id.asc()).all()
        return [UserResponse.model_validate(user) for user in users]

    @staticmethod
    def get_user(db: Session, user_id: int) -> User | None:
        return db.query(User).filter(User.id == user_id).first()

    @staticmethod
    def create_user(db: Session, payload: UserCreate) -> User:
        user = User(
            username=payload.username,
            email=payload.email,
            hashed_password=hash_password(payload.password),
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def username_taken(db: Session, username: str) -> bool:
        return db.query(User).filter(User.username == username).first() is not None
