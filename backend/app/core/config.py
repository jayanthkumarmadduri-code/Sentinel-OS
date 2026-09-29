from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    APP_NAME: str = "SentinelOS API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False

    HOST: str = "127.0.0.1"
    PORT: int = 8000

    DATABASE_URL: str = "sqlite:///./data/sentinel.db"

    LOG_LEVEL: str = "INFO"
    API_PREFIX: str = "/api/v1"

    AI_PROVIDER: str = "ollama"
    AI_API_KEY: str | None = None
    AI_MODEL: str = "gemma:31b"
    AI_REASONING_EFFORT: str | None = None

    # OpenAI API key (shared for AI and voice providers)
    OPENAI_API_KEY: str | None = None

    SECRET_KEY: str = "sentinelos-dev-secret-change-me-please"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    DEFAULT_ADMIN_USERNAME: str = "admin"
    DEFAULT_ADMIN_PASSWORD: str = "admin"

    # Memory configuration
    MEMORY_ENABLED: bool = True
    MEMORY_MAX_CONTENT_LENGTH: int = 1000
    MEMORY_MAX_PER_USER: int = 100
    MEMORY_RECALL_LIMIT: int = 10
    MEMORY_SHORT_TERM_LIMIT: int = 20

    # Vision configuration
    VISION_PROVIDER: str = "mock"
    VISION_MODEL: str = "sentinel-vision-mock-v1"
    VISION_MAX_IMAGE_SIZE: int = 10 * 1024 * 1024  # 10MB
    VISION_MAX_DIMENSIONS: int = 4096  # 4096x4096

    # Voice configuration
    VOICE_STT_PROVIDER: str = "mock"
    VOICE_TTS_PROVIDER: str = "mock"
    VOICE_STT_MODEL: str = "sentinel-mock-stt-v1"
    VOICE_TTS_MODEL: str = "sentinel-mock-tts-v1"
    VOICE_TTS_VOICE: str = "alloy"  # OpenAI TTS voice
    VOICE_MAX_AUDIO_SIZE: int = 10 * 1024 * 1024  # 10MB

    # Voice hardware configuration (Phase 8C)
    VOICE_HARDWARE_ENABLED: bool = False  # Hardware disabled by default
    VOICE_INPUT_SAMPLE_RATE: int = Field(default=16000, gt=0, le=192000)
    VOICE_INPUT_CHANNELS: int = Field(default=1, gt=0, le=8)
    VOICE_MAX_RECORD_SECONDS: float = Field(default=30.0, gt=0, le=300)
    VOICE_SILENCE_THRESHOLD: float = Field(default=0.01, ge=0, le=1)
    VOICE_SILENCE_DURATION: float = Field(default=0.5, ge=0, le=60)
    VOICE_OUTPUT_GAIN: float = Field(default=1.0, ge=0, le=2)
    VOICE_PRE_SILENCE_MS: int = Field(default=100, ge=0, le=5000)
    VOICE_POST_SILENCE_MS: int = Field(default=100, ge=0, le=5000)

    # Computer-use configuration (Phase 9)
    COMPUTER_USE_ENABLED: bool = False  # Computer-use disabled by default
    COMPUTER_SCREEN_MAX_WIDTH: int = Field(default=1920, gt=0, le=7680)
    COMPUTER_SCREEN_MAX_HEIGHT: int = Field(default=1080, gt=0, le=4320)
    COMPUTER_MAX_ACTIONS_PER_REQUEST: int = Field(default=10, gt=0, le=100)
    COMPUTER_ACTION_TIMEOUT: int = Field(default=30, gt=0, le=300)
    COMPUTER_REQUIRE_CONFIRMATION_FOR_CLICK: bool = True
    COMPUTER_REQUIRE_CONFIRMATION_FOR_TEXT: bool = True
    COMPUTER_REQUIRE_CONFIRMATION_FOR_KEYPRESS: bool = True

    # Workflow configuration (Phase 10)
    WORKFLOW_ENABLED: bool = False  # Workflow disabled by default
    WORKFLOW_MAX_STEPS: int = Field(default=10, gt=0, le=50)
    WORKFLOW_MAX_RETRIES_PER_STEP: int = Field(default=2, gt=0, le=5)
    WORKFLOW_MAX_REPLANS: int = Field(default=1, gt=0, le=3)
    WORKFLOW_MAX_DURATION: int = Field(default=300, gt=0, le=3600)  # 5 minutes default, max 1 hour
    WORKFLOW_MAX_TOOL_CALLS: int = Field(default=20, gt=0, le=100)
    WORKFLOW_REQUIRE_CONFIRMATION_FOR_COMPUTER_ACTIONS: bool = True

    # Audit configuration (Phase 12A)
    AUDIT_MAX_QUERY_LIMIT: int = Field(default=200, gt=0, le=1000)

    # Server-bound confirmation configuration (Phase 12B)
    CONFIRMATION_TTL_SECONDS: int = Field(default=300, gt=0, le=3600)

    # Per-user permission enforcement (Phase 12C).
    # False preserves Phase 9-12B behavior (all actions allowed when
    # computer-use is enabled). True enables default-deny per-user grants.
    PERMISSIONS_ENFORCED: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
