from app.tools.base import Tool, ToolExecutionError, ToolNotFoundError, ToolRegistrationError, ToolResult, ToolPermission
from app.tools.registry import ToolRegistry
from app.tools.builtin import SystemInfoTool, CalculatorTool, DateTimeTool, UnitConversionTool
from app.core.config import settings

__all__ = [
    "Tool",
    "ToolResult",
    "ToolExecutionError",
    "ToolNotFoundError",
    "ToolRegistrationError",
    "ToolPermission",
    "ToolRegistry",
    "SystemInfoTool",
    "CalculatorTool",
    "DateTimeTool",
    "UnitConversionTool",
]


def get_default_tool_registry() -> ToolRegistry:
    """Create a tool registry with default built-in tools."""
    registry = ToolRegistry()
    registry.register(SystemInfoTool())
    registry.register(CalculatorTool())
    registry.register(DateTimeTool())
    registry.register(UnitConversionTool())

    # Register computer-use tool only if enabled
    if settings.COMPUTER_USE_ENABLED:
        from app.tools.builtin.computer_use import ComputerUseTool
        registry.register(ComputerUseTool())

    return registry
