from pydantic import BaseModel, Field


class SentinelChatRequest(BaseModel):
    """Request schema for Sentinel Orchestrator chat endpoint."""
    message: str = Field(..., min_length=1, description="User message to process")


class SentinelChatResponse(BaseModel):
    """Response schema for Sentinel Orchestrator chat endpoint."""
    response: str = Field(..., description="Generated response from the orchestrator")
    intent: str = Field(..., description="Classified intent of the request")
    requires_tool: bool = Field(..., description="Whether the request requires a tool")
    tool_name: str | None = Field(None, description="Name of the required tool, if any")
    status: str = Field(..., description="Status of the orchestration (completed, awaiting_tool, failed)")
