from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.api.deps import get_current_user
from app.core.logging import get_logger
from app.vision.models import ImageInput
from app.vision.service import VisionService, VisionServiceProviderError, get_vision_service

logger = get_logger(__name__)

router = APIRouter(prefix="/vision", tags=["vision"])


@router.post("/analyze", status_code=status.HTTP_200_OK)
async def analyze_image(
    image: UploadFile = File(..., description="Image file to analyze"),
    instruction: str | None = Form(None, description="Optional instruction for vision analysis"),
    current_user = Depends(get_current_user),
    vision_service: VisionService = Depends(get_vision_service),
) -> dict:
    """Analyze an image and return a structured visual observation."""
    try:
        # Read image data
        image_data = await image.read()

        # Get MIME type from uploaded file
        mime_type = image.content_type or "image/png"

        # Create image input
        image_input = ImageInput(
            image_data=image_data,
            mime_type=mime_type,
            source="upload",
        )

        # Analyze image
        response = vision_service.analyze_image(image_input, instruction)

        return {
            "observation": response.observation,
            "provider": response.provider,
            "model": response.model,
        }

    except (ValueError, VisionServiceProviderError) as exc:
        logger.warning("Image validation failed: %s", str(exc))
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        )
    except Exception as exc:
        logger.exception("Vision analysis failed")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Vision analysis failed",
        )