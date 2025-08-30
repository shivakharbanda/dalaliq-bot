"""
Conversation memory manager for financial advisory bot
"""
import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta

import os
import logging
from .user_schemas import UserProfile, UserContext, ConversationMetadata, RiskTolerance, InvestmentExperience

logger = logging.getLogger(__name__)

# Try to import Zep, fallback to simple file-based memory if not available
ZEP_AVAILABLE = False
try:
    import zep_python
    from .zep_client import FinancialMemoryClient
    if os.getenv("ZEP_API_KEY"):
        ZEP_AVAILABLE = True
        logger.info("Zep memory backend available and configured")
except (ImportError, Exception) as e:
    logger.warning(f"Zep not available: {e}")

if not ZEP_AVAILABLE:
    from .fallback_memory import FallbackMemoryManager

class ConversationMemoryManager:
    """Manages user conversation memory and context for financial advisory"""
    
    def __init__(self):
        if ZEP_AVAILABLE:
            logger.info("Using Zep memory backend")
            self.memory_backend = FinancialMemoryClient()
        else:
            logger.warning("Zep not available, using fallback file-based memory")
            self.memory_backend = FallbackMemoryManager()
        
        self.user_profiles: Dict[str, UserProfile] = {}
        
    async def get_user_context(self, user_id: str) -> UserContext:
        """Get complete user context including profile and memory"""
        try:
            # Delegate to backend
            return await self.memory_backend.get_user_context(user_id)
        except Exception as e:
            logger.error(f"Error getting user context for {user_id}: {e}")
            # Return basic context
            profile = UserProfile(user_id=user_id)
            return UserContext(profile=profile)
    
    async def add_conversation(self, user_id: str, user_message: str, 
                             ai_response: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Add new conversation exchange to memory"""
        try:
            return await self.memory_backend.add_conversation(user_id, user_message, ai_response, metadata)
        except Exception as e:
            logger.error(f"Error adding conversation for user {user_id}: {e}")
            return False
    
    async def search_relevant_context(self, user_id: str, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Search user's memory for relevant context to current query"""
        try:
            return await self.memory_backend.search_relevant_context(user_id, query, limit)
        except Exception as e:
            logger.error(f"Error searching context for user {user_id}: {e}")
            return []
    
    async def update_user_preferences(self, user_id: str, preferences: Dict[str, Any]) -> bool:
        """Update user preferences based on conversation"""
        try:
            return await self.memory_backend.update_user_preferences(user_id, preferences)
        except Exception as e:
            logger.error(f"Error updating user preferences for {user_id}: {e}")
            return False
    
    async def get_user_profile(self, user_id: str) -> UserProfile:
        """Get user profile"""
        try:
            return await self.memory_backend.get_user_profile(user_id)
        except Exception as e:
            logger.error(f"Error getting user profile for {user_id}: {e}")
            return UserProfile(user_id=user_id)
    
    async def clear_user_memory(self, user_id: str) -> bool:
        """Clear all memory for a user (for testing or user request)"""
        try:
            return await self.memory_backend.clear_user_memory(user_id)
        except Exception as e:
            logger.error(f"Error clearing memory for user {user_id}: {e}")
            return False