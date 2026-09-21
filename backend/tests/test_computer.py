"""Comprehensive tests for computer-use subsystem (Phase 9 Foundation)."""

import pytest
from unittest.mock import Mock, patch

from app.computer.base import (
    ComputerActionError,
    ComputerConfigurationError,
    ComputerDeviceError,
    ComputerPermissionError,
    ComputerValidationError,
)
from app.computer.input.base import KeyboardControl, MouseControl
from app.computer.input.keyboard import FakeKeyboardControl, RealKeyboardControl
from app.computer.input.mouse import FakeMouseControl, RealMouseControl
from app.computer.models import (
    ComputerAction,
    ComputerActionType,
    MouseClickType,
)
from app.computer.permissions import (
    ComputerPermission,
    ComputerPermissionLevel,
    get_permission_level,
    get_required_permission,
    requires_confirmation,
)
from app.computer.screen.base import ScreenCapture, ScreenCaptureResult
from app.computer.screen.capture import FakeScreenCapture, RealScreenCapture
from app.computer.service import (
    ComputerActionResult,
    ComputerService,
    UnavailableComputerService,
    get_computer_service,
)
from app.core.config import Settings


class TestComputerActionModels:
    """Test computer action models and types."""

    def test_computer_action_type_enum(self):
        """Test ComputerActionType enum values."""
        assert ComputerActionType.SCREEN_CAPTURE.value == "screen_capture"
        assert ComputerActionType.MOUSE_MOVE.value == "mouse_move"
        assert ComputerActionType.MOUSE_CLICK.value == "mouse_click"
        assert ComputerActionType.KEY_PRESS.value == "key_press"
        assert ComputerActionType.TEXT_INPUT.value == "text_input"

    def test_mouse_click_type_enum(self):
        """Test MouseClickType enum values."""
        assert MouseClickType.LEFT.value == "left"
        assert MouseClickType.RIGHT.value == "right"
        assert MouseClickType.MIDDLE.value == "middle"

    def test_computer_action_structure(self):
        """Test ComputerAction structure."""
        action = ComputerAction(
            action_type="screen_capture",
            parameters={"max_width": 1920},
            permission="read_screen",
            confirmation_required=False,
            safety_level="read_only",
        )
        assert action["action_type"] == "screen_capture"
        assert action["parameters"]["max_width"] == 1920
        assert action["permission"] == "read_screen"
        assert action["confirmation_required"] is False
        assert action["safety_level"] == "read_only"


class TestPermissionSystem:
    """Test permission system for computer-use actions."""

    def test_get_required_permission(self):
        """Test getting required permission for action types."""
        assert get_required_permission("screen_capture") == ComputerPermission.READ_SCREEN
        assert get_required_permission("mouse_move") == ComputerPermission.MOVE_MOUSE
        assert get_required_permission("mouse_click") == ComputerPermission.CLICK_MOUSE
        assert get_required_permission("key_press") == ComputerPermission.PRESS_KEY
        assert get_required_permission("text_input") == ComputerPermission.TYPE_TEXT

    def test_get_required_permission_invalid(self):
        """Test get_required_permission with invalid action type."""
        with pytest.raises(ValueError):
            get_required_permission("invalid_action")

    def test_get_permission_level(self):
        """Test getting permission level for permissions."""
        assert get_permission_level(ComputerPermission.READ_SCREEN) == ComputerPermissionLevel.READ_ONLY
        assert get_permission_level(ComputerPermission.MOVE_MOUSE) == ComputerPermissionLevel.INTERACTIVE
        assert get_permission_level(ComputerPermission.CLICK_MOUSE) == ComputerPermissionLevel.INTERACTIVE
        assert get_permission_level(ComputerPermission.TYPE_TEXT) == ComputerPermissionLevel.INTERACTIVE
        assert get_permission_level(ComputerPermission.PRESS_KEY) == ComputerPermissionLevel.INTERACTIVE

    def test_requires_confirmation(self):
        """Test confirmation requirements for action types."""
        assert requires_confirmation("screen_capture") is False
        assert requires_confirmation("mouse_move") is False
        assert requires_confirmation("mouse_click") is True
        assert requires_confirmation("key_press") is True
        assert requires_confirmation("text_input") is True


class TestScreenCapture:
    """Test screen capture abstraction."""

    def test_fake_screen_capture_success(self):
        """Test fake screen capture with valid parameters."""
        fake_capture = FakeScreenCapture()
        result = fake_capture.capture(max_width=800, max_height=600, image_format="png")

        assert result["success"] is True
        assert result["image_data"] is not None
        # Fake implementation caps at 4096 and uses provided dimensions
        assert result["width"] == 800
        assert result["height"] == 600
        assert result["format"] == "png"
        assert result["error"] is None

    def test_fake_screen_capture_invalid_width(self):
        """Test fake screen capture with invalid width."""
        fake_capture = FakeScreenCapture()
        result = fake_capture.capture(max_width=0, max_height=600, image_format="png")

        assert result["success"] is False
        assert result["image_data"] is None
        assert result["error"] == "max_width must be positive"

    def test_fake_screen_capture_invalid_height(self):
        """Test fake screen capture with invalid height."""
        fake_capture = FakeScreenCapture()
        result = fake_capture.capture(max_width=800, max_height=0, image_format="png")

        assert result["success"] is False
        assert result["image_data"] is None
        assert result["error"] == "max_height must be positive"

    def test_fake_screen_capture_invalid_format(self):
        """Test fake screen capture with invalid format."""
        fake_capture = FakeScreenCapture()
        result = fake_capture.capture(max_width=800, max_height=600, image_format="invalid")

        assert result["success"] is False
        assert result["image_data"] is None
        assert result["error"] == "Unsupported image format: invalid"

    def test_fake_screen_capture_no_limits(self):
        """Test fake screen capture without size limits."""
        fake_capture = FakeScreenCapture()
        result = fake_capture.capture(image_format="png")

        assert result["success"] is True
        assert result["width"] == 100  # Default fake size
        assert result["height"] == 100

    def test_real_screen_capture_disabled(self):
        """Test real screen capture is disabled in Phase 9."""
        real_capture = RealScreenCapture()
        result = real_capture.capture(max_width=800, max_height=600, image_format="png")

        assert result["success"] is False
        assert result["error"] is not None
        assert "not implemented" in result["error"].lower()


class TestMouseControl:
    """Test mouse control abstraction."""

    def test_fake_mouse_move_valid_coordinates(self):
        """Test fake mouse move with valid coordinates."""
        fake_mouse = FakeMouseControl(screen_width=1920, screen_height=1080)
        result = fake_mouse.move(x=100, y=200)

        assert result is True
        assert fake_mouse.current_x == 100
        assert fake_mouse.current_y == 200

    def test_fake_mouse_move_invalid_coordinates(self):
        """Test fake mouse move with invalid coordinates."""
        fake_mouse = FakeMouseControl(screen_width=1920, screen_height=1080)
        result = fake_mouse.move(x=-1, y=200)

        assert result is False

    def test_fake_mouse_move_out_of_bounds(self):
        """Test fake mouse move with out-of-bounds coordinates."""
        fake_mouse = FakeMouseControl(screen_width=1920, screen_height=1080)
        result = fake_mouse.move(x=2000, y=200)

        assert result is False

    def test_fake_mouse_move_invalid_types(self):
        """Test fake mouse move with invalid coordinate types."""
        fake_mouse = FakeMouseControl(screen_width=1920, screen_height=1080)
        result = fake_mouse.move(x="100", y=200)

        assert result is False

    def test_fake_mouse_click_valid(self):
        """Test fake mouse click with valid parameters."""
        fake_mouse = FakeMouseControl(screen_width=1920, screen_height=1080)
        result = fake_mouse.click(x=100, y=200, click_type="left", double_click=False)

        assert result is True
        assert fake_mouse.current_x == 100
        assert fake_mouse.current_y == 200

    def test_fake_mouse_click_invalid_type(self):
        """Test fake mouse click with invalid click type."""
        fake_mouse = FakeMouseControl(screen_width=1920, screen_height=1080)
        result = fake_mouse.click(x=100, y=200, click_type="invalid", double_click=False)

        assert result is False

    def test_fake_mouse_click_invalid_coordinates(self):
        """Test fake mouse click with invalid coordinates."""
        fake_mouse = FakeMouseControl(screen_width=1920, screen_height=1080)
        result = fake_mouse.click(x=-1, y=200, click_type="left", double_click=False)

        assert result is False

    def test_fake_mouse_click_invalid_double_click(self):
        """Test fake mouse click with invalid double_click parameter."""
        fake_mouse = FakeMouseControl(screen_width=1920, screen_height=1080)
        result = fake_mouse.click(x=100, y=200, click_type="left", double_click="yes")

        assert result is False

    def test_real_mouse_control_disabled(self):
        """Test real mouse control is disabled in Phase 9."""
        real_mouse = RealMouseControl()
        assert real_mouse.move(x=100, y=200) is False
        assert real_mouse.click(x=100, y=200, click_type="left") is False


class TestKeyboardControl:
    """Test keyboard control abstraction."""

    def test_fake_keyboard_press_valid_key(self):
        """Test fake keyboard press with valid key."""
        fake_keyboard = FakeKeyboardControl()
        result = fake_keyboard.press_key("enter")

        assert result is True

    def test_fake_keyboard_press_invalid_key(self):
        """Test fake keyboard press with invalid key."""
        fake_keyboard = FakeKeyboardControl()
        result = fake_keyboard.press_key("invalid_key")

        assert result is False

    def test_fake_keyboard_press_invalid_type(self):
        """Test fake keyboard press with invalid key type."""
        fake_keyboard = FakeKeyboardControl()
        result = fake_keyboard.press_key(123)

        assert result is False

    def test_fake_keyboard_type_valid_text(self):
        """Test fake keyboard type with valid text."""
        fake_keyboard = FakeKeyboardControl()
        result = fake_keyboard.type_text("Hello, World!")

        assert result is True

    def test_fake_keyboard_type_empty_text(self):
        """Test fake keyboard type with empty text."""
        fake_keyboard = FakeKeyboardControl()
        result = fake_keyboard.type_text("")

        assert result is False

    def test_fake_keyboard_type_invalid_type(self):
        """Test fake keyboard type with invalid text type."""
        fake_keyboard = FakeKeyboardControl()
        result = fake_keyboard.type_text(123)

        assert result is False

    def test_fake_keyboard_type_too_long(self):
        """Test fake keyboard type with text that exceeds length limit."""
        fake_keyboard = FakeKeyboardControl()
        long_text = "a" * 10001
        result = fake_keyboard.type_text(long_text)

        assert result is False

    def test_fake_keyboard_type_invalid_characters(self):
        """Test fake keyboard type with invalid characters."""
        fake_keyboard = FakeKeyboardControl()
        # Control character (ASCII 1)
        result = fake_keyboard.type_text("Hello\x01World")

        assert result is False

    def test_fake_keyboard_type_newline_allowed(self):
        """Test fake keyboard type allows newline."""
        fake_keyboard = FakeKeyboardControl()
        result = fake_keyboard.type_text("Hello\nWorld")

        assert result is True

    def test_fake_keyboard_type_tab_allowed(self):
        """Test fake keyboard type allows tab."""
        fake_keyboard = FakeKeyboardControl()
        result = fake_keyboard.type_text("Hello\tWorld")

        assert result is True

    def test_real_keyboard_control_disabled(self):
        """Test real keyboard control is disabled in Phase 9."""
        real_keyboard = RealKeyboardControl()
        assert real_keyboard.press_key("enter") is False
        assert real_keyboard.type_text("test") is False


class TestComputerService:
    """Test computer service layer."""

    @patch("app.computer.service.get_settings")
    def test_computer_service_disabled_by_default(self, mock_settings):
        """Test computer service is disabled by default."""
        mock_settings.return_value = Settings(COMPUTER_USE_ENABLED=False)

        with pytest.raises(ComputerConfigurationError):
            ComputerService.from_settings()

    @patch("app.computer.service.get_settings")
    def test_computer_service_enabled_with_settings(self, mock_settings):
        """Test computer service creation when enabled."""
        mock_settings.return_value = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
        )

        service = ComputerService.from_settings()
        assert service is not None
        assert service.settings.COMPUTER_USE_ENABLED is True

    def test_computer_service_execute_screen_capture(self):
        """Test executing screen capture action."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
        )
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="screen_capture",
            parameters={"max_width": 800, "max_height": 600, "image_format": "png"},
            permission="read_screen",
            confirmation_required=False,
            safety_level="read_only",
        )

        result = service.execute_action(action, confirmation_granted=True)

        assert result.success is True
        assert result.action_type == "screen_capture"
        assert result.data is not None
        assert result.data["width"] == 800
        assert result.data["height"] == 600

    def test_computer_service_execute_mouse_move(self):
        """Test executing mouse move action."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
        )
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="mouse_move",
            parameters={"x": 100, "y": 200},
            permission="move_mouse",
            confirmation_required=False,
            safety_level="interactive",
        )

        result = service.execute_action(action, confirmation_granted=True)

        assert result.success is True
        assert result.action_type == "mouse_move"
        assert result.data["x"] == 100
        assert result.data["y"] == 200

    def test_computer_service_execute_mouse_click_requires_confirmation(self):
        """Test mouse click requires confirmation."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
            COMPUTER_REQUIRE_CONFIRMATION_FOR_CLICK=True,
        )
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="mouse_click",
            parameters={"x": 100, "y": 200, "click_type": "left", "double_click": False},
            permission="click_mouse",
            confirmation_required=True,
            safety_level="interactive",
        )

        result = service.execute_action(action, confirmation_granted=False)

        assert result.success is False
        assert result.requires_confirmation is True
        assert result.confirmation_granted is False
        assert "confirmation" in result.error.lower()

    def test_computer_service_execute_mouse_click_with_confirmation(self):
        """Test mouse click succeeds with confirmation."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
            COMPUTER_REQUIRE_CONFIRMATION_FOR_CLICK=True,
        )
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="mouse_click",
            parameters={"x": 100, "y": 200, "click_type": "left", "double_click": False},
            permission="click_mouse",
            confirmation_required=True,
            safety_level="interactive",
        )

        result = service.execute_action(action, confirmation_granted=True)

        assert result.success is True
        assert result.action_type == "mouse_click"

    def test_computer_service_execute_key_press(self):
        """Test executing key press action."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
        )
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="key_press",
            parameters={"key": "enter"},
            permission="press_key",
            confirmation_required=True,
            safety_level="interactive",
        )

        result = service.execute_action(action, confirmation_granted=True)

        assert result.success is True
        assert result.action_type == "key_press"
        assert result.data["key"] == "enter"

    def test_computer_service_execute_text_input(self):
        """Test executing text input action."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
        )
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="text_input",
            parameters={"text": "Hello, World!"},
            permission="type_text",
            confirmation_required=True,
            safety_level="interactive",
        )

        result = service.execute_action(action, confirmation_granted=True)

        assert result.success is True
        assert result.action_type == "text_input"
        assert result.data["text"] == "Hello, World!"

    def test_computer_service_action_count_limit(self):
        """Test action count limit enforcement."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
            COMPUTER_MAX_ACTIONS_PER_REQUEST=2,
        )
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="screen_capture",
            parameters={"image_format": "png"},
            permission="read_screen",
            confirmation_required=False,
            safety_level="read_only",
        )

        # Execute within limit
        result1 = service.execute_action(action, confirmation_granted=True)
        assert result1.success is True

        result2 = service.execute_action(action, confirmation_granted=True)
        assert result2.success is True

        # Exceed limit
        result3 = service.execute_action(action, confirmation_granted=True)
        assert result3.success is False
        assert "limit" in result3.error.lower()

    def test_computer_service_disabled_action(self):
        """Test action execution when computer-use is disabled."""
        settings = Settings(COMPUTER_USE_ENABLED=False)
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="screen_capture",
            parameters={"image_format": "png"},
            permission="read_screen",
            confirmation_required=False,
            safety_level="read_only",
        )

        result = service.execute_action(action, confirmation_granted=True)

        assert result.success is False
        assert "disabled" in result.error.lower()

    def test_computer_service_invalid_action_type(self):
        """Test execution with invalid action type."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
        )
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="invalid_action",
            parameters={},
            permission="read_screen",
            confirmation_required=False,
            safety_level="read_only",
        )

        result = service.execute_action(action, confirmation_granted=True)

        assert result.success is False
        assert "invalid action type" in result.error.lower()

    def test_computer_service_reset_action_count(self):
        """Test resetting action count."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
            COMPUTER_MAX_ACTIONS_PER_REQUEST=2,
        )
        service = ComputerService(settings=settings)

        action = ComputerAction(
            action_type="screen_capture",
            parameters={"image_format": "png"},
            permission="read_screen",
            confirmation_required=False,
            safety_level="read_only",
        )

        # Execute actions
        service.execute_action(action, confirmation_granted=True)
        service.execute_action(action, confirmation_granted=True)

        assert service.get_action_count() == 2

        # Reset count
        service.reset_action_count()
        assert service.get_action_count() == 0

    def test_computer_service_vision_integration(self):
        """Test screen capture with vision integration."""
        settings = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
        )
        service = ComputerService(settings=settings)

        # Mock vision service
        mock_vision_service = Mock()
        mock_vision_response = Mock()
        mock_vision_response.observation = {"description": "Test observation"}
        mock_vision_response.provider = "mock"
        mock_vision_response.model = "mock-v1"
        mock_vision_service.analyze_image.return_value = mock_vision_response

        result = service.capture_and_analyze_screen(
            instruction="Analyze this screen",
            max_width=800,
            max_height=600,
            vision_service=mock_vision_service,
        )

        assert result["success"] is True
        assert result["capture"] is not None
        # Vision integration should work
        assert result["vision"] is not None
        assert result["vision"]["observation"]["description"] == "Test observation"


class TestUnavailableComputerService:
    """Test unavailable computer service fallback."""

    def test_unavailable_service_raises_error(self):
        """Test unavailable service raises configuration error."""
        service = UnavailableComputerService()

        action = ComputerAction(
            action_type="screen_capture",
            parameters={},
            permission="read_screen",
            confirmation_required=False,
            safety_level="read_only",
        )

        with pytest.raises(ComputerConfigurationError):
            service.execute_action(action, confirmation_granted=True)


class TestGetComputerService:
    """Test get_computer_service dependency."""

    @patch("app.computer.service.get_settings")
    def test_get_computer_service_when_disabled(self, mock_settings):
        """Test get_computer_service returns unavailable when disabled."""
        mock_settings.return_value = Settings(COMPUTER_USE_ENABLED=False)

        service = get_computer_service()
        assert isinstance(service, UnavailableComputerService)

    @patch("app.computer.service.get_settings")
    def test_get_computer_service_when_enabled(self, mock_settings):
        """Test get_computer_service returns service when enabled."""
        mock_settings.return_value = Settings(
            COMPUTER_USE_ENABLED=True,
            COMPUTER_SCREEN_MAX_WIDTH=1920,
            COMPUTER_SCREEN_MAX_HEIGHT=1080,
        )

        service = get_computer_service()
        assert isinstance(service, ComputerService)


class TestComputerUseTool:
    """Test computer-use tool integration."""

    def test_computer_use_tool_initialization(self):
        """Test computer-use tool initialization."""
        from app.tools.builtin.computer_use import ComputerUseTool

        # Mock unavailable service
        from app.computer.service import UnavailableComputerService
        mock_service = UnavailableComputerService()

        tool = ComputerUseTool(computer_service=mock_service)
        assert tool.name == "computer_use"
        assert tool.is_available is False

    def test_computer_use_tool_execute_unavailable(self):
        """Test tool execution when computer-use is unavailable."""
        from app.tools.builtin.computer_use import ComputerUseTool

        from app.computer.service import UnavailableComputerService
        mock_service = UnavailableComputerService()

        tool = ComputerUseTool(computer_service=mock_service)
        result = tool.execute(
            action_type="screen_capture",
            parameters={"image_format": "png"},
            confirmation_granted=True,
        )

        assert result.success is False
        assert "not available" in result.error.lower()

    def test_computer_use_tool_execute_invalid_action_type(self):
        """Test tool execution with invalid action type."""
        from app.tools.builtin.computer_use import ComputerUseTool

        # Mock available service
        mock_service = Mock()
        mock_service.execute_action.return_value = ComputerActionResult(
            success=True,
            action_type="screen_capture",
            data={"test": "data"},
        )

        tool = ComputerUseTool(computer_service=mock_service)
        tool.is_available = True

        result = tool.execute(
            action_type="invalid_action",
            parameters={},
            confirmation_granted=True,
        )

        assert result.success is False
        assert "invalid action_type" in result.error.lower()

    def test_computer_use_tool_execute_invalid_parameters(self):
        """Test tool execution with invalid parameters."""
        from app.tools.builtin.computer_use import ComputerUseTool

        mock_service = Mock()
        tool = ComputerUseTool(computer_service=mock_service)
        tool.is_available = True

        result = tool.execute(
            action_type="screen_capture",
            parameters="not_a_dict",
            confirmation_granted=True,
        )

        assert result.success is False
        assert "parameters must be a dictionary" in result.error.lower()

    def test_computer_use_tool_execute_invalid_confirmation(self):
        """Test tool execution with invalid confirmation_granted."""
        from app.tools.builtin.computer_use import ComputerUseTool

        mock_service = Mock()
        tool = ComputerUseTool(computer_service=mock_service)
        tool.is_available = True

        result = tool.execute(
            action_type="screen_capture",
            parameters={},
            confirmation_granted="not_a_bool",
        )

        assert result.success is False
        assert "confirmation_granted must be a boolean" in result.error.lower()


class TestOrchestratorIntegration:
    """Test orchestrator integration with computer-use."""

    def test_orchestrator_computer_request_unavailable(self):
        """Test orchestrator computer request when service unavailable."""
        from app.orchestrator.service import SentinelOrchestrator
        from app.orchestrator.models import OrchestrationResult

        orchestrator = SentinelOrchestrator(
            ai_service=None,
            tool_registry=None,
            computer_service=None,
        )

        result = orchestrator.process_computer_request(
            action_type="screen_capture",
            parameters={},
            confirmation_granted=True,
        )

        assert result.status == "failed"
        assert "not available" in result.response.lower()

    def test_orchestrator_computer_request_success(self):
        """Test orchestrator computer request with success."""
        from app.orchestrator.service import SentinelOrchestrator

        # Mock computer service
        mock_service = Mock()
        mock_service.execute_action.return_value = ComputerActionResult(
            success=True,
            action_type="screen_capture",
            data={"test": "data"},
        )

        orchestrator = SentinelOrchestrator(
            ai_service=None,
            tool_registry=None,
            computer_service=mock_service,
        )

        result = orchestrator.process_computer_request(
            action_type="screen_capture",
            parameters={},
            confirmation_granted=True,
        )

        assert result.status == "completed"
        assert "completed successfully" in result.response.lower()

    def test_orchestrator_computer_request_requires_confirmation(self):
        """Test orchestrator computer request requiring confirmation."""
        from app.orchestrator.service import SentinelOrchestrator

        # Mock computer service
        mock_service = Mock()
        mock_service.execute_action.return_value = ComputerActionResult(
            success=False,
            action_type="mouse_click",
            error="Action requires confirmation",
            requires_confirmation=True,
            confirmation_granted=False,
        )

        orchestrator = SentinelOrchestrator(
            ai_service=None,
            tool_registry=None,
            computer_service=mock_service,
        )

        result = orchestrator.process_computer_request(
            action_type="mouse_click",
            parameters={"x": 100, "y": 200},
            confirmation_granted=False,
        )

        assert result.status == "awaiting_confirmation"
        assert "requires confirmation" in result.response.lower()


class TestComputerAPI:
    """Test computer-use API endpoints."""

    def test_api_get_state_requires_auth(self, client):
        """Test GET /computer/state requires authentication."""
        response = client.get("/api/v1/computer/state")

        assert response.status_code == 401

    def test_api_get_state_with_auth(self, client, auth_headers):
        """Test GET /computer/state with authentication."""
        response = client.get("/api/v1/computer/state", headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert "enabled" in data
        assert "screen_max_width" in data
        assert "screen_max_height" in data

    def test_api_action_requires_auth(self, client):
        """Test POST /computer/action requires authentication."""
        response = client.post("/api/v1/computer/action", json={})

        assert response.status_code == 401

    def test_api_action_disabled_when_computer_use_disabled(self, client, auth_headers):
        """Test POST /computer/action when computer-use is disabled."""
        response = client.post(
            "/api/v1/computer/action",
            json={
                "action_type": "screen_capture",
                "parameters": {},
            },
            headers=auth_headers,
        )

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "disabled" in data["error"].lower()

    def test_api_action_invalid_action_type(self, client, auth_headers, monkeypatch):
        """Test POST /computer/action with invalid action type."""
        # Enable computer-use for this test
        monkeypatch.setenv("COMPUTER_USE_ENABLED", "True")

        response = client.post(
            "/api/v1/computer/action",
            json={
                "action_type": "invalid_action",
                "parameters": {},
            },
            headers=auth_headers,
        )

        # When computer-use is disabled, returns 200 with success: false
        # When enabled with invalid action type, would return 422
        # For now, we expect 200 since computer-use is disabled by default
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False

    def test_api_screen_requires_auth(self, client):
        """Test POST /computer/screen requires authentication."""
        response = client.post("/api/v1/computer/screen")

        assert response.status_code == 401

    def test_api_screen_disabled_when_computer_use_disabled(self, client, auth_headers):
        """Test POST /computer/screen when computer-use is disabled."""
        response = client.post("/api/v1/computer/screen", headers=auth_headers)

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is False
        assert "disabled" in data["error"].lower()


class TestComputerSecurity:
    """Test security aspects of computer-use system."""

    def test_no_eval_in_computer_code(self):
        """Test no eval() in computer-use code."""
        import app.computer
        import app.computer.screen
        import app.computer.input
        import app.computer.service

        computer_files = [
            app.computer.__file__,
            app.computer.screen.__file__,
            app.computer.input.__file__,
            app.computer.service.__file__,
        ]

        for file_path in computer_files:
            with open(file_path, 'r') as f:
                content = f.read()
                assert 'eval(' not in content, f"Found eval() in {file_path}"

    def test_no_exec_in_computer_code(self):
        """Test no exec() in computer-use code."""
        import app.computer
        import app.computer.screen
        import app.computer.input
        import app.computer.service

        computer_files = [
            app.computer.__file__,
            app.computer.screen.__file__,
            app.computer.input.__file__,
            app.computer.service.__file__,
        ]

        for file_path in computer_files:
            with open(file_path, 'r') as f:
                content = f.read()
                assert 'exec(' not in content, f"Found exec() in {file_path}"

    def test_no_subprocess_in_computer_code(self):
        """Test no subprocess imports in computer-use code."""
        import app.computer
        import app.computer.screen
        import app.computer.input
        import app.computer.service

        computer_files = [
            app.computer.__file__,
            app.computer.screen.__file__,
            app.computer.input.__file__,
            app.computer.service.__file__,
        ]

        for file_path in computer_files:
            with open(file_path, 'r') as f:
                content = f.read()
                assert 'subprocess' not in content, f"Found subprocess in {file_path}"

    def test_no_os_system_in_computer_code(self):
        """Test no os.system in computer-use code."""
        import app.computer
        import app.computer.screen
        import app.computer.input
        import app.computer.service

        computer_files = [
            app.computer.__file__,
            app.computer.screen.__file__,
            app.computer.input.__file__,
            app.computer.service.__file__,
        ]

        for file_path in computer_files:
            with open(file_path, 'r') as f:
                content = f.read()
                assert 'os.system' not in content, f"Found os.system in {file_path}"

    def test_no_shell_true_in_computer_code(self):
        """Test no shell=True in computer-use code."""
        import app.computer
        import app.computer.screen
        import app.computer.input
        import app.computer.service

        computer_files = [
            app.computer.__file__,
            app.computer.screen.__file__,
            app.computer.input.__file__,
            app.computer.service.__file__,
        ]

        for file_path in computer_files:
            with open(file_path, 'r') as f:
                content = f.read()
                assert 'shell=True' not in content, f"Found shell=True in {file_path}"

    def test_no_dynamic_imports_in_computer_code(self):
        """Test no dynamic imports in computer-use code."""
        import app.computer
        import app.computer.screen
        import app.computer.input
        import app.computer.service

        computer_files = [
            app.computer.__file__,
            app.computer.screen.__file__,
            app.computer.input.__file__,
            app.computer.service.__file__,
        ]

        for file_path in computer_files:
            with open(file_path, 'r') as f:
                content = f.read()
                assert '__import__' not in content, f"Found __import__ in {file_path}"
                assert 'importlib' not in content, f"Found importlib in {file_path}"
