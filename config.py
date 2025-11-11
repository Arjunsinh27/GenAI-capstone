"""
Configuration management using Azure Key Vault
Loads all secrets and environment variables
"""
import os
import logging
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

logger = logging.getLogger(__name__)


class Config:
    """Application configuration loaded from Key Vault"""
    
    def __init__(self):
        """Initialize configuration from Key Vault and environment variables"""
        
        # Key Vault URL from environment
        keyvault_url = os.getenv("AZURE_KEYVAULT_URL")
        
        if not keyvault_url:
            raise ValueError("AZURE_KEYVAULT_URL environment variable not set")
        
        # Use Managed Identity to access Key Vault (production-grade security)
        credential = DefaultAzureCredential()
        secret_client = SecretClient(vault_url=keyvault_url, credential=credential)
        
        # Load secrets from Key Vault
        logger.info("Loading secrets from Key Vault...")
        self.openai_endpoint = secret_client.get_secret("openai-endpoint").value
        self.openai_key = secret_client.get_secret("openai-api-key").value
        self.search_endpoint = secret_client.get_secret("search-endpoint").value
        self.search_key = secret_client.get_secret("search-admin-key").value
        
        # Load configuration from environment variables
        self.search_index_sensor = os.getenv("SEARCH_INDEX_SENSOR", "manufacturing-sensor-data")
        self.search_index_manuals = os.getenv("SEARCH_INDEX_MANUALS", "manufacturing-manuals")
        self.embedding_model = os.getenv("EMBEDDING_MODEL", "text-embedding-3-large")
        self.chat_model = os.getenv("CHAT_MODEL", "gpt-4o")
        
        # Session configuration
        self.max_conversation_messages = 7  # Keep last 7 messages for context
        self.session_timeout_minutes = 30   # Clear inactive sessions after 30 mins
        
        logger.info("✅ Configuration loaded successfully")
        logger.info(f"   Chat Model: {self.chat_model}")
        logger.info(f"   Embedding Model: {self.embedding_model}")
        logger.info(f"   Search Endpoint: {self.search_endpoint}")


# Singleton instance
_config_instance = None


def get_config() -> Config:
    """Get or create singleton config instance"""
    global _config_instance
    if _config_instance is None:
        _config_instance = Config()
    return _config_instance