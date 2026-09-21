from dataclasses import dataclass
from typing import Self


@dataclass(frozen=True)
class ImageInput:
    """Clean representation for screenshot/image input."""
    image_data: bytes
    mime_type: str
    width: int | None = None
    height: int | None = None
    source: str | None = None

    def validate(
        self,
        max_image_size: int = 10 * 1024 * 1024,  # 10MB default
        max_dimensions: int = 4096,  # 4096x4096 default
    ) -> Self:
        """Validate the image input."""
        if not self.image_data:
            raise ValueError("Image data cannot be empty")

        if not self.mime_type:
            raise ValueError("MIME type is required")

        supported_mime_types = {
            "image/png",
            "image/jpeg",
            "image/jpg",
            "image/webp",
        }

        if self.mime_type.lower() not in supported_mime_types:
            raise ValueError(f"Unsupported MIME type: {self.mime_type}")

        # Validate image size
        if len(self.image_data) > max_image_size:
            raise ValueError(
                f"Image size exceeds maximum allowed size of {max_image_size} bytes"
            )

        # Validate dimensions if provided
        if self.width and self.width > max_dimensions:
            raise ValueError(
                f"Image width exceeds maximum allowed dimension of {max_dimensions}"
            )

        if self.height and self.height > max_dimensions:
            raise ValueError(
                f"Image height exceeds maximum allowed dimension of {max_dimensions}"
            )

        return self


@dataclass(frozen=True)
class VisualObservation:
    """Structured visual observation result."""
    description: str
    elements: list[dict]
    text: list[str]
    confidence: float | None = None
    metadata: dict | None = None

    def to_dict(self) -> dict:
        """Convert observation to dictionary."""
        return {
            "description": self.description,
            "elements": self.elements,
            "text": self.text,
            "confidence": self.confidence,
            "metadata": self.metadata or {},
        }