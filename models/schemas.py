"""
Pydantic models for request/response validation
Following OpenAPI/REST API best practices
"""
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
from datetime import datetime


class ChatRequest(BaseModel):
    """Request model for chat endpoint"""
    message: str = Field(..., min_length=1, max_length=2000, description="User message")
    session_id: Optional[str] = Field(None, description="Session ID for conversation continuity")
    
    class Config:
        json_schema_extra = {
            "example": {
                "message": "Show all anomalies today",
                "session_id": "session_abc123"
            }
        }


class ChatResponse(BaseModel):
    """Response model for chat endpoint"""
    session_id: str = Field(..., description="Session ID for this conversation")
    response: str = Field(..., description="Assistant's response")
    chart_data: Optional[Dict[str, Any]] = Field(None, description="Chart data if visualization requested")
    function_calls: List[str] = Field(default_factory=list, description="Functions called to generate response")
    timestamp: str = Field(..., description="Response timestamp (ISO 8601)")
    
    class Config:
        json_schema_extra = {
            "example": {
                "session_id": "session_abc123",
                "response": "Found 3 anomalies today...",
                "chart_data": None,
                "function_calls": ["get_all_anomalies"],
                "timestamp": "2025-01-15T10:30:00Z"
            }
        }


class ResetRequest(BaseModel):
    """Request model for session reset"""
    session_id: str = Field(..., description="Session ID to reset")


class HealthResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Service status")
    timestamp: str = Field(..., description="Current timestamp")
    version: str = Field(..., description="API version")