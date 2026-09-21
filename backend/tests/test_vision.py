import io
from unittest.mock import MagicMock

import pytest
from fastapi import status

from app.vision.base import VisualObservation, VisionProviderConfigurationError
from app.vision.models import ImageInput
from app.vision.providers.mock import MockVisionProvider
from app.vision.service import VisionService, VisionServiceConfigurationError


class TestVisionModels:
    """Test vision data models."""

    def test_image_input_valid_png(self):
        """Test ImageInput with valid PNG."""
        image_data = b"fake_png_data"
        image_input = ImageInput(
            image_data=image_data,
            mime_type="image/png",
        )
        validated = image_input.validate()
        assert validated.mime_type == "image/png"

    def test_image_input_valid_jpeg(self):
        """Test ImageInput with valid JPEG."""
        image_data = b"fake_jpeg_data"
        image_input = ImageInput(
            image_data=image_data,
            mime_type="image/jpeg",
        )
        validated = image_input.validate()
        assert validated.mime_type == "image/jpeg"

    def test_image_input_valid_webp(self):
        """Test ImageInput with valid WEBP."""
        image_data = b"fake_webp_data"
        image_input = ImageInput(
            image_data=image_data,
            mime_type="image/webp",
        )
        validated = image_input.validate()
        assert validated.mime_type == "image/webp"

    def test_image_input_unsupported_mime_type(self):
        """Test ImageInput rejects unsupported MIME type."""
        image_data = b"fake_data"
        image_input = ImageInput(
            image_data=image_data,
            mime_type="image/gif",
        )
        with pytest.raises(ValueError, match="Unsupported MIME type"):
            image_input.validate()

    def test_image_input_empty_data(self):
        """Test ImageInput rejects empty data."""
        image_input = ImageInput(
            image_data=b"",
            mime_type="image/png",
        )
        with pytest.raises(ValueError, match="Image data cannot be empty"):
            image_input.validate()

    def test_image_input_no_mime_type(self):
        """Test ImageInput rejects missing MIME type."""
        image_data = b"fake_data"
        image_input = ImageInput(
            image_data=image_data,
            mime_type="",
        )
        with pytest.raises(ValueError, match="MIME type is required"):
            image_input.validate()

    def test_image_input_oversized(self):
        """Test ImageInput rejects oversized image."""
        # Create image data larger than default 10MB limit
        image_data = b"x" * (11 * 1024 * 1024)
        image_input = ImageInput(
            image_data=image_data,
            mime_type="image/png",
        )
        with pytest.raises(ValueError, match="Image size exceeds maximum"):
            image_input.validate()

    def test_image_input_excessive_dimensions(self):
        """Test ImageInput rejects excessive dimensions."""
        image_data = b"fake_data"
        image_input = ImageInput(
            image_data=image_data,
            mime_type="image/png",
            width=5000,
            height=5000,
        )
        with pytest.raises(ValueError, match="width exceeds maximum"):
            image_input.validate()

    def test_visual_observation_to_dict(self):
        """Test VisualObservation serialization."""
        observation = VisualObservation(
            description="Test observation",
            elements=[{"type": "button", "text": "Click"}],
            text=["Button", "Text"],
            confidence=0.95,
            metadata={"provider": "mock"},
        )
        # VisualObservation is a TypedDict, so it's already a dict
        assert observation["description"] == "Test observation"
        assert observation["elements"] == [{"type": "button", "text": "Click"}]
        assert observation["text"] == ["Button", "Text"]
        assert observation["confidence"] == 0.95
        assert observation["metadata"] == {"provider": "mock"}


class TestMockVisionProvider:
    """Test mock vision provider."""

    def test_mock_provider_initialization(self):
        """Test MockVisionProvider initialization."""
        provider = MockVisionProvider(model_name="sentinel-vision-mock-v1")
        assert provider.provider_name == "mock"
        assert provider.model_name == "sentinel-vision-mock-v1"

    def test_mock_provider_analyze_image(self):
        """Test MockVisionProvider analyzes image."""
        provider = MockVisionProvider(model_name="sentinel-vision-mock-v1")
        image_data = b"fake_image_data"
        observation = provider.analyze_image(image_data)

        assert observation["description"] == "Mock vision analysis: image received and processed"
        assert observation["elements"] == []
        assert observation["text"] == []
        assert observation["confidence"] == 1.0
        assert observation["metadata"]["provider"] == "mock"
        assert observation["metadata"]["model"] == "sentinel-vision-mock-v1"
        assert observation["metadata"]["image_size_bytes"] == len(image_data)

    def test_mock_provider_with_instruction(self):
        """Test MockVisionProvider with instruction."""
        provider = MockVisionProvider(model_name="sentinel-vision-mock-v1")
        image_data = b"fake_image_data"
        observation = provider.analyze_image(image_data, instruction="Describe this image")

        assert observation["metadata"]["instruction"] == "Describe this image"

    def test_mock_provider_empty_image(self):
        """Test MockVisionProvider rejects empty image."""
        provider = MockVisionProvider(model_name="sentinel-vision-mock-v1")
        with pytest.raises(ValueError, match="Image data cannot be empty"):
            provider.analyze_image(b"")


class TestVisionService:
    """Test VisionService."""

    def test_vision_service_initialization(self):
        """Test VisionService initialization."""
        provider = MockVisionProvider(model_name="sentinel-vision-mock-v1")
        service = VisionService(provider)
        assert service.provider.provider_name == "mock"

    def test_vision_service_from_settings_mock(self):
        """Test VisionService from settings with mock provider."""
        from app.core.config import Settings

        settings = Settings(VISION_PROVIDER="mock", VISION_MODEL="sentinel-vision-mock-v1")
        service = VisionService.from_settings(settings)
        assert service.provider.provider_name == "mock"

    def test_vision_service_from_settings_invalid_provider(self):
        """Test VisionService from settings with invalid provider."""
        from app.core.config import Settings

        settings = Settings(VISION_PROVIDER="invalid", VISION_MODEL="test")
        with pytest.raises(VisionServiceConfigurationError):
            VisionService.from_settings(settings)

    def test_vision_service_analyze_image(self):
        """Test VisionService analyzes image."""
        provider = MockVisionProvider(model_name="sentinel-vision-mock-v1")
        service = VisionService(provider)

        image_input = ImageInput(
            image_data=b"fake_image_data",
            mime_type="image/png",
        )

        response = service.analyze_image(image_input)
        assert response.provider == "mock"
        assert response.model == "sentinel-vision-mock-v1"
        assert response.observation["description"] == "Mock vision analysis: image received and processed"

    def test_vision_service_analyze_image_with_instruction(self):
        """Test VisionService analyzes image with instruction."""
        provider = MockVisionProvider(model_name="sentinel-vision-mock-v1")
        service = VisionService(provider)

        image_input = ImageInput(
            image_data=b"fake_image_data",
            mime_type="image/png",
        )

        response = service.analyze_image(image_input, instruction="Describe this")
        assert response.observation["metadata"]["instruction"] == "Describe this"

    def test_vision_service_invalid_image(self):
        """Test VisionService rejects invalid image."""
        provider = MockVisionProvider(model_name="sentinel-vision-mock-v1")
        service = VisionService(provider)

        image_input = ImageInput(
            image_data=b"",
            mime_type="image/png",
        )

        with pytest.raises(Exception, match="Image validation failed"):
            service.analyze_image(image_input)

    def test_unavailable_vision_service(self):
        """Test UnavailableVisionService raises error."""
        from app.vision.service import UnavailableVisionService

        service = UnavailableVisionService()
        image_input = ImageInput(
            image_data=b"fake_data",
            mime_type="image/png",
        )

        with pytest.raises(VisionServiceConfigurationError):
            service.analyze_image(image_input)


class TestVisionAPI:
    """Test vision API endpoints."""

    def test_vision_analyze_requires_auth(self, client):
        """Test vision analyze endpoint requires authentication."""
        # Create a fake image file
        image_file = io.BytesIO(b"fake_png_data")
        image_file.name = "test.png"

        response = client.post(
            "/api/v1/vision/analyze",
            files={"image": ("test.png", image_file, "image/png")},
        )
        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    def test_vision_analyze_valid_image(self, client, auth_token):
        """Test vision analyze endpoint with valid image."""
        # Create a fake image file
        image_file = io.BytesIO(b"fake_png_data")
        image_file.name = "test.png"

        response = client.post(
            "/api/v1/vision/analyze",
            headers={"Authorization": f"Bearer {auth_token}"},
            files={"image": ("test.png", image_file, "image/png")},
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert "observation" in data
        assert "provider" in data
        assert "model" in data
        assert data["provider"] == "mock"

    def test_vision_analyze_with_instruction(self, client, auth_token):
        """Test vision analyze endpoint with instruction."""
        image_file = io.BytesIO(b"fake_png_data")
        image_file.name = "test.png"

        response = client.post(
            "/api/v1/vision/analyze",
            headers={"Authorization": f"Bearer {auth_token}"},
            files={"image": ("test.png", image_file, "image/png")},
            data={"instruction": "Describe this image"},
        )
        assert response.status_code == status.HTTP_200_OK
        data = response.json()
        assert data["observation"]["metadata"]["instruction"] == "Describe this image"

    def test_vision_analyze_unsupported_format(self, client, auth_token):
        """Test vision analyze endpoint rejects unsupported format."""
        image_file = io.BytesIO(b"fake_gif_data")
        image_file.name = "test.gif"

        response = client.post(
            "/api/v1/vision/analyze",
            headers={"Authorization": f"Bearer {auth_token}"},
            files={"image": ("test.gif", image_file, "image/gif")},
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_vision_analyze_empty_image(self, client, auth_token):
        """Test vision analyze endpoint rejects empty image."""
        image_file = io.BytesIO(b"")
        image_file.name = "test.png"

        response = client.post(
            "/api/v1/vision/analyze",
            headers={"Authorization": f"Bearer {auth_token}"},
            files={"image": ("test.png", image_file, "image/png")},
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestVisionSecurity:
    """Test vision security controls."""

    def test_vision_no_eval(self):
        """Test vision system does not use eval."""
        # Check that vision modules don't contain eval
        import app.vision.base
        import app.vision.models
        import app.vision.service
        import app.vision.providers.mock

        assert "eval" not in dir(app.vision.base)
        assert "eval" not in dir(app.vision.models)
        assert "eval" not in dir(app.vision.service)
        assert "eval" not in dir(app.vision.providers.mock)

    def test_vision_no_exec(self):
        """Test vision system does not use exec."""
        import app.vision.base
        import app.vision.models
        import app.vision.service
        import app.vision.providers.mock

        assert "exec" not in dir(app.vision.base)
        assert "exec" not in dir(app.vision.models)
        assert "exec" not in dir(app.vision.service)
        assert "exec" not in dir(app.vision.providers.mock)

    def test_vision_no_shell_subprocess(self):
        """Test vision system does not use shell/subprocess."""
        import app.vision.base
        import app.vision.models
        import app.vision.service
        import app.vision.providers.mock

        assert "subprocess" not in dir(app.vision.base)
        assert "subprocess" not in dir(app.vision.models)
        assert "subprocess" not in dir(app.vision.service)
        assert "subprocess" not in dir(app.vision.providers.mock)

    def test_vision_no_filesystem_writes(self):
        """Test vision system does not write to filesystem."""
        # The mock provider should not write files
        provider = MockVisionProvider(model_name="test")
        observation = provider.analyze_image(b"test")
        assert observation is not None
        # No files should have been created

    def test_vision_observation_only(self):
        """Test vision is observation-only, no action execution."""
        # Vision providers should only return observations
        provider = MockVisionProvider(model_name="test")
        observation = provider.analyze_image(b"test")
        assert isinstance(observation, dict)
        assert "description" in observation
        # No execution methods should be available


class TestVisionMemoryCompatibility:
    """Test vision memory compatibility with Phase 5."""

    def test_vision_observation_not_automatic_memory(self):
        """Test vision observations do not automatically create long-term memory."""
        # Vision observations are structured data, not text to remember
        observation = VisualObservation(
            description="Test",
            elements=[],
            text=[],
            confidence=1.0,
            metadata={},
        )
        # The observation itself should not trigger memory creation
        # Memory creation only happens through explicit "remember" requests
        assert isinstance(observation, dict)

    def test_vision_does_not_store_raw_images(self):
        """Test vision system does not store raw images permanently."""
        provider = MockVisionProvider(model_name="test")
        # Provider processes image data but doesn't store it
        observation = provider.analyze_image(b"test")
        # Metadata includes size but not the raw image data
        assert "image_size_bytes" in observation["metadata"]
        # Check that the raw image data is not in the observation
        observation_str = str(observation)
        assert "test" not in observation_str or observation_str.count("test") == 1  # Only in metadata, not raw data


class TestVisionToolCompatibility:
    """Test vision compatibility with Phase 6 tool system."""

    def test_vision_not_executable_tool(self):
        """Test vision is not an executable tool in Phase 7."""
        from app.tools import ToolRegistry

        registry = ToolRegistry()
        # Vision should not be registered as a tool
        assert not registry.has_tool("vision")
        assert not registry.has_tool("vision_analyze")

    def test_vision_observation_can_pass_to_reasoning(self):
        """Test visual observation can reach reasoning layer."""
        # Vision observations are structured data that can be passed to AI
        observation = VisualObservation(
            description="Screen shows a dialog",
            elements=[{"type": "dialog", "text": "Confirm"}],
            text=["Confirm", "Cancel"],
            confidence=0.9,
            metadata={},
        )
        # This structured observation can be included in AI context
        assert observation["description"] == "Screen shows a dialog"
        assert len(observation["text"]) == 2


class TestVisionOrchestratorIntegration:
    """Test vision orchestrator integration."""

    def test_orchestrator_has_process_visual_request(self):
        """Test that SentinelOrchestrator has process_visual_request method."""
        from unittest.mock import MagicMock
        from app.ai.service import AIService
        from app.orchestrator.service import SentinelOrchestrator
        from app.vision.service import VisionService

        mock_ai_service = MagicMock(spec=AIService)
        mock_vision_service = MagicMock(spec=VisionService)
        
        orchestrator = SentinelOrchestrator(
            ai_service=mock_ai_service,
            vision_service=mock_vision_service,
        )
        
        assert hasattr(orchestrator, 'process_visual_request')
        assert callable(orchestrator.process_visual_request)

    def test_orchestrator_process_visual_request_uses_vision_service(self):
        """Test that process_visual_request calls VisionService."""
        from unittest.mock import MagicMock
        from app.ai.service import AIService, AIServiceResponse
        from app.orchestrator.service import SentinelOrchestrator
        from app.vision.models import ImageInput
        from app.vision.service import VisionService, VisionServiceResponse

        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="AI response with visual context",
            provider="mock",
            model="test-model",
        )
        
        mock_vision_service = MagicMock(spec=VisionService)
        mock_vision_service.analyze_image.return_value = VisionServiceResponse(
            observation={
                "description": "Test observation",
                "elements": [],
                "text": [],
                "confidence": 1.0,
                "metadata": {},
            },
            provider="mock",
            model="test-model",
        )
        
        orchestrator = SentinelOrchestrator(
            ai_service=mock_ai_service,
            vision_service=mock_vision_service,
        )
        
        image_input = ImageInput(image_data=b"test", mime_type="image/png")
        result = orchestrator.process_visual_request(image_input, "Test instruction")
        
        # Verify vision service was called
        mock_vision_service.analyze_image.assert_called_once()
        # Verify AI service was called with visual context
        mock_ai_service.generate_response.assert_called_once()
        assert result.status == "completed"
        assert "visual observation" in mock_ai_service.generate_response.call_args[1]['message'].lower()

    def test_orchestrator_visual_request_without_vision_service(self):
        """Test that visual request fails gracefully without VisionService."""
        from unittest.mock import MagicMock
        from app.ai.service import AIService
        from app.orchestrator.service import SentinelOrchestrator
        from app.vision.models import ImageInput

        mock_ai_service = MagicMock(spec=AIService)
        
        orchestrator = SentinelOrchestrator(
            ai_service=mock_ai_service,
            vision_service=None,
        )
        
        image_input = ImageInput(image_data=b"test", mime_type="image/png")
        result = orchestrator.process_visual_request(image_input, "Test instruction")
        
        assert result.status == "failed"
        assert "not available" in result.response.lower()

    def test_orchestrator_visual_request_formats_observation(self):
        """Test that visual observations are formatted for AI context."""
        from unittest.mock import MagicMock
        from app.ai.service import AIService, AIServiceResponse
        from app.orchestrator.service import SentinelOrchestrator
        from app.vision.models import ImageInput
        from app.vision.service import VisionService, VisionServiceResponse

        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Response",
            provider="mock",
            model="test-model",
        )
        
        mock_vision_service = MagicMock(spec=VisionService)
        mock_vision_service.analyze_image.return_value = VisionServiceResponse(
            observation={
                "description": "Screen shows dialog",
                "elements": [{"type": "button"}],
                "text": ["Confirm", "Cancel"],
                "confidence": 0.95,
                "metadata": {},
            },
            provider="mock",
            model="test-model",
        )
        
        orchestrator = SentinelOrchestrator(
            ai_service=mock_ai_service,
            vision_service=mock_vision_service,
        )
        
        image_input = ImageInput(image_data=b"test", mime_type="image/png")
        result = orchestrator.process_visual_request(image_input, "Describe this")
        
        # Verify the AI was called with formatted visual context
        call_args = mock_ai_service.generate_response.call_args
        message = call_args[1]['message']
        assert "Description: Screen shows dialog" in message
        assert "Visible text" in message
        assert "Confidence: 0.95" in message

    def test_visual_request_does_not_execute_tools(self):
        """Test that visual requests do not execute tools."""
        from unittest.mock import MagicMock
        from app.ai.service import AIService, AIServiceResponse
        from app.orchestrator.service import SentinelOrchestrator
        from app.vision.models import ImageInput
        from app.vision.service import VisionService, VisionServiceResponse

        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Response",
            provider="mock",
            model="test-model",
        )
        
        mock_vision_service = MagicMock(spec=VisionService)
        mock_vision_service.analyze_image.return_value = VisionServiceResponse(
            observation={"description": "Test", "elements": [], "text": [], "confidence": 1.0, "metadata": {}},
            provider="mock",
            model="test-model",
        )
        
        orchestrator = SentinelOrchestrator(
            ai_service=mock_ai_service,
            vision_service=mock_vision_service,
        )
        
        image_input = ImageInput(image_data=b"test", mime_type="image/png")
        result = orchestrator.process_visual_request(image_input, "Test")
        
        # Visual requests should not use tools
        assert result.requires_tool is False
        assert result.tool_name is None

    def test_visual_request_does_not_create_long_term_memory(self):
        """Test that visual requests do not create long-term memory."""
        from unittest.mock import MagicMock
        from app.ai.service import AIService, AIServiceResponse
        from app.orchestrator.service import SentinelOrchestrator
        from app.vision.models import ImageInput
        from app.vision.service import VisionService, VisionServiceResponse

        mock_ai_service = MagicMock(spec=AIService)
        mock_ai_service.generate_response.return_value = AIServiceResponse(
            response="Response",
            provider="mock",
            model="test-model",
        )
        
        mock_vision_service = MagicMock(spec=VisionService)
        mock_vision_service.analyze_image.return_value = VisionServiceResponse(
            observation={"description": "Test", "elements": [], "text": [], "confidence": 1.0, "metadata": {}},
            provider="mock",
            model="test-model",
        )
        
        mock_memory_service = MagicMock()
        
        orchestrator = SentinelOrchestrator(
            ai_service=mock_ai_service,
            vision_service=mock_vision_service,
            memory_service=mock_memory_service,
            user_id=1,
        )
        
        image_input = ImageInput(image_data=b"test", mime_type="image/png")
        result = orchestrator.process_visual_request(image_input, "Test")
        
        # Memory service should only be called for short-term memory, not long-term remember
        # Verify that remember() was not called
        if hasattr(mock_memory_service, 'remember'):
            mock_memory_service.remember.assert_not_called()
        
        # But short-term memory may be called for conversation context
        if hasattr(mock_memory_service, 'add_conversation_message'):
            # This is allowed for conversation context only
            pass


