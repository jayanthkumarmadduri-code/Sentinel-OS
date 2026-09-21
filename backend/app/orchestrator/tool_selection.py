from typing import TypedDict


class ToolSelectionDecision(TypedDict):
    """Structured decision from model-assisted tool selection."""
    requires_tool: bool
    tool_name: str | None
    parameters: dict
    reasoning: str | None


class ToolValidationError(Exception):
    """Raised when tool selection validation fails."""
    pass


class ToolSelectionError(Exception):
    """Raised when model-assisted tool selection fails."""
    pass
