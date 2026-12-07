from enum import Enum
from typing import Literal


class TaskIntent(str, Enum):
    """Classification of user request intent."""
    CONVERSATION = "conversation"
    QUESTION = "question"
    TASK = "task"


class OrchestrationRequest:
    """User request for orchestration."""
    def __init__(self, message: str):
        if not message or not message.strip():
            raise ValueError("Message cannot be empty")
        self.message = message.strip()


class OrchestrationDecision:
    """Decision made by the planner about how to handle the request."""
    def __init__(
        self,
        intent: TaskIntent,
        requires_tool: bool,
        tool_name: str | None = None,
        reasoning: str | None = None,
        parameters: dict | None = None,
    ):
        self.intent = intent
        self.requires_tool = requires_tool
        self.tool_name = tool_name
        self.reasoning = reasoning
        # Validated tool parameters. Additive: defaults to an empty mapping so
        # existing decisions (and zero-parameter tools) behave unchanged.
        self.parameters = dict(parameters or {})


class OrchestrationResult:
    """Final result from orchestration."""
    def __init__(
        self,
        response: str,
        intent: TaskIntent,
        requires_tool: bool,
        tool_name: str | None = None,
        status: Literal["completed", "awaiting_tool", "failed"] = "completed",
    ):
        self.response = response
        self.intent = intent
        self.requires_tool = requires_tool
        self.tool_name = tool_name
        self.status = status
