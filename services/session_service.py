"""
Session management service
Handles conversation history and context using in-memory storage
Production: Would use Redis for distributed session storage
"""
import logging
from typing import Dict, List, Optional
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


class SessionStore:
    """
    In-memory session storage
    
    Production considerations:
    - For scale: Use Redis with session expiration
    - For persistence: Use Azure Cosmos DB or Table Storage
    - For multi-instance: Use distributed cache
    
    Current implementation is suitable for demo/single-instance deployment
    """
    
    def __init__(self, max_messages: int = 7):
        """
        Initialize session store
        
        Args:
            max_messages: Maximum number of messages to keep in conversation history
        """
        self.sessions: Dict[str, Dict] = {}
        self.max_messages = max_messages
        logger.info(f"Session store initialized (max_messages={max_messages})")
    
    def get_session(self, session_id: str) -> Dict:
        """
        Get or create session
        
        Args:
            session_id: Unique session identifier
            
        Returns:
            Session dictionary with messages and metadata
        """
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                "messages": [],
                "metadata": {},
                "created_at": datetime.now(timezone.utc).isoformat(),
                "last_active": datetime.now(timezone.utc).isoformat()
            }
            logger.info(f"Created new session: {session_id}")
        
        return self.sessions[session_id]
    
    def add_message(
        self, 
        session_id: str, 
        role: str, 
        content: str, 
        metadata: Optional[Dict] = None
    ) -> None:
        """
        Add message to session with automatic pruning
        
        Args:
            session_id: Session identifier
            role: Message role ('user' or 'assistant')
            content: Message content
            metadata: Optional metadata (e.g., function calls, machine IDs)
        """
        session = self.get_session(session_id)
        
        message = {
            "role": role,
            "content": content,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        if metadata:
            message["metadata"] = metadata
        
        session["messages"].append(message)
        session["last_active"] = datetime.now(timezone.utc).isoformat()
        
        # Sliding window: Keep only last N messages
        if len(session["messages"]) > self.max_messages:
            removed = len(session["messages"]) - self.max_messages
            session["messages"] = session["messages"][-self.max_messages:]
            logger.debug(f"Pruned {removed} old messages from session {session_id}")
    
    def get_conversation_history(self, session_id: str) -> List[Dict]:
        """
        Get conversation history formatted for OpenAI API
        
        Args:
            session_id: Session identifier
            
        Returns:
            List of messages in OpenAI format
        """
        session = self.get_session(session_id)
        return [
            {"role": msg["role"], "content": msg["content"]} 
            for msg in session["messages"]
        ]
    
    def clear_session(self, session_id: str) -> bool:
        """
        Clear/delete session
        
        Args:
            session_id: Session identifier
            
        Returns:
            True if session was deleted, False if not found
        """
        if session_id in self.sessions:
            del self.sessions[session_id]
            logger.info(f"Cleared session: {session_id}")
            return True
        return False
    
    def update_metadata(self, session_id: str, metadata: Dict) -> None:
        """
        Update session metadata (e.g., current machine_id, time_range)
        
        Args:
            session_id: Session identifier
            metadata: Metadata dictionary to update
        """
        session = self.get_session(session_id)
        session["metadata"].update(metadata)
    
    def get_session_count(self) -> int:
        """Get total number of active sessions"""
        return len(self.sessions)