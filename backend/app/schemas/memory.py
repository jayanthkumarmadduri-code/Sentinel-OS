"""Pydantic schemas for memory API."""

from pydantic import BaseModel, Field


class MemoryCreateRequest(BaseModel):
    """Request schema for creating a memory."""
    memory_type: str = Field(..., description="Type of memory: preference, fact, or context")
    content: str = Field(..., min_length=1, max_length=1000, description="Memory content")


class MemoryUpdateRequest(BaseModel):
    """Request schema for updating a memory."""
    content: str | None = Field(None, min_length=1, max_length=1000, description="New memory content")
    memory_type: str | None = Field(None, description="New memory type")


class MemoryResponse(BaseModel):
    """Response schema for a single memory."""
    id: int
    user_id: int
    memory_type: str
    content: str
    created_at: str
    updated_at: str
    is_active: bool


class MemoryListResponse(BaseModel):
    """Response schema for listing memories."""
    memories: list[MemoryResponse]
    count: int
