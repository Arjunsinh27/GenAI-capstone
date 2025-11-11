"""
Manufacturing IoT Chat API - Main Application
Production-grade modular FastAPI backend
"""
import logging
import uuid
from datetime import datetime, timezone
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

# Import configuration and services
from config import get_config
from models.schemas import ChatRequest, ChatResponse, ResetRequest, HealthResponse
from services.session_service import SessionStore
from services.search_service import SearchService
from services.openai_service import OpenAIService

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global service instances (initialized at startup)
config = None
session_store = None
search_service = None
openai_service = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager
    Initializes services on startup, cleans up on shutdown
    """
    global config, session_store, search_service, openai_service
    
    logger.info("🚀 Starting Manufacturing IoT Chat API...")
    
    try:
        # Load configuration
        config = get_config()
        
        # Initialize services
        session_store = SessionStore(max_messages=config.max_conversation_messages)
        
        search_service = SearchService(
            search_endpoint=config.search_endpoint,
            search_key=config.search_key,
            sensor_index=config.search_index_sensor,
            manuals_index=config.search_index_manuals
        )
        
        openai_service = OpenAIService(
            openai_endpoint=config.openai_endpoint,
            openai_key=config.openai_key,
            embedding_model=config.embedding_model,
            chat_model=config.chat_model,
            search_service=search_service
        )
        
        logger.info("✅ All services initialized successfully")
        logger.info(f"📊 Active sessions: {session_store.get_session_count()}")
        
    except Exception as e:
        logger.error(f"❌ Startup failed: {e}")
        raise
    
    yield  # Application runs
    
    # Cleanup on shutdown
    logger.info("Shutting down Manufacturing IoT Chat API...")


# Create FastAPI application
app = FastAPI(
    title="Manufacturing IoT Chat API",
    description="Production-grade RAG-based assistant for manufacturing sensor data analysis",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/api/health", response_model=HealthResponse)
async def health_check():
    """
    Health check endpoint
    Returns service status and basic information
    """
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now(timezone.utc).isoformat(),
        version="1.0.0"
    )


@app.post("/api/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """
    Main chat endpoint with OpenAI function calling
    
    Supports:
    - Semantic search (troubleshooting)
    - Get all anomalies (filtered queries)
    - Latest machine status
    - Sensor trends (with chart data)
    """
    try:
        # Generate session ID if not provided
        session_id = request.session_id or str(uuid.uuid4())
        
        logger.info(f"Processing chat request (session: {session_id})")
        
        # Add user message to session
        session_store.add_message(session_id, "user", request.message)
        
        # Get conversation history
        conversation_history = session_store.get_conversation_history(session_id)
        
        # Process with OpenAI
        result = openai_service.process_chat(request.message, conversation_history[:-1])
        
        # Add assistant response to session
        session_store.add_message(
            session_id, 
            "assistant", 
            result["response"],
            metadata={"function_calls": result["function_calls"]}
        )
        
        return ChatResponse(
            session_id=session_id,
            response=result["response"],
            chart_data=result["chart_data"],
            function_calls=result["function_calls"],
            timestamp=datetime.now(timezone.utc).isoformat()
        )
    
    except Exception as e:
        logger.error(f"Chat endpoint error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@app.post("/api/chat/reset")
async def reset_chat(request: ResetRequest):
    """
    Reset chat session
    Clears conversation history
    """
    try:
        success = session_store.clear_session(request.session_id)
        
        return {
            "status": "success" if success else "not_found",
            "message": "Session cleared" if success else "Session not found",
            "session_id": request.session_id
        }
    except Exception as e:
        logger.error(f"Reset endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ============================================================================
# Serve Frontend Static Files
# ============================================================================

# Mount static files directory
app.mount("/static", StaticFiles(directory="static", html=True), name="static")


@app.get("/")
async def serve_frontend():
    """Serve frontend HTML"""
    return FileResponse("static/index.html")


# ============================================================================
# Application Info
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)