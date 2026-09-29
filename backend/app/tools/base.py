from enum import Enum
from typing import Protocol, TypedDict, runtime_checkable


class ToolPermission(str, Enum):
    """Permission categories for tools."""
    READ_ONLY = "read_only"
    SAFE_COMPUTATION = "safe_computation"
    # Phase 12C: tools that interact with the environment (e.g. computer
    # use). Classification only — user-level enforcement lives in
    # ComputerService.
    INTERACTIVE = "interactive"


class ToolParameter(TypedDict):
    """Schema for a tool parameter."""
    name: str
    type: str
    description: str
    required: bool


@runtime_checkable
class Tool(Protocol):
    """Protocol for Sentinel tools."""
    
    name: str
    description: str
    parameters: list[ToolParameter]
    permission: ToolPermission
    
    def execute(self, **kwargs) -> "ToolResult":
        """Execute the tool with given parameters."""
        ...


class ToolResult:
    """Structured result from tool execution."""
    
    def __init__(
        self,
        success: bool,
        data: dict | str | None = None,
        error: str | None = None,
    ):
        self.success = success
        self.data = data
        self.error = error
    
    def to_dict(self) -> dict:
        """Convert result to dictionary for API responses."""
        result = {
            "success": self.success,
        }
        if self.data is not None:
            result["data"] = self.data
        if self.error is not None:
            result["error"] = self.error
        return result


class ToolExecutionError(Exception):
    """Raised when tool execution fails."""
    pass


class ToolNotFoundError(Exception):
    """Raised when a requested tool is not found in the registry."""
    pass


class ToolRegistrationError(Exception):
    """Raised when tool registration fails."""
    pass
