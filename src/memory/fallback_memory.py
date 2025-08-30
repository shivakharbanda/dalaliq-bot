"""
Fallback memory manager that works without Zep (temporary solution)
"""
import json
import os
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
from .user_schemas import UserProfile, UserContext

logger = logging.getLogger(__name__)

class FallbackMemoryManager:
    """Simple file-based memory manager as fallback when Zep is not available"""
    
    def __init__(self):
        self.memory_dir = "user_memory"
        self.user_profiles: Dict[str, UserProfile] = {}
        self._ensure_memory_dir()
        
    def _ensure_memory_dir(self):
        """Create memory directory if it doesn't exist"""
        if not os.path.exists(self.memory_dir):
            os.makedirs(self.memory_dir)
            
    def _get_user_file(self, user_id: str) -> str:
        """Get file path for user memory"""
        return os.path.join(self.memory_dir, f"user_{user_id}.json")
        
    async def get_user_context(self, user_id: str) -> UserContext:
        """Get user context from file"""
        try:
            profile = await self._get_or_create_user_profile(user_id)
            
            # Load conversation history from file
            user_file = self._get_user_file(user_id)
            recent_conversations = []
            conversation_summary = None
            
            if os.path.exists(user_file):
                with open(user_file, 'r') as f:
                    data = json.load(f)
                    recent_conversations = data.get('conversations', [])[-10:]  # Last 10
                    conversation_summary = data.get('summary', None)
                    
            return UserContext(
                profile=profile,
                recent_conversations=recent_conversations,
                conversation_summary=conversation_summary,
                extracted_facts={},
                last_interaction=datetime.now()
            )
            
        except Exception as e:
            logger.error(f"Error getting user context for {user_id}: {e}")
            profile = UserProfile(user_id=user_id)
            return UserContext(profile=profile)
    
    async def add_conversation(self, user_id: str, user_message: str, 
                             ai_response: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Add conversation to file"""
        try:
            user_file = self._get_user_file(user_id)
            
            # Load existing data
            data = {'conversations': [], 'summary': None}
            if os.path.exists(user_file):
                with open(user_file, 'r') as f:
                    data = json.load(f)
            
            # Add new conversation
            conversation = {
                'role': 'user',
                'content': user_message,
                'timestamp': datetime.now().isoformat(),
                'metadata': metadata or {}
            }
            
            # Add assistant response
            assistant_conversation = {
                'role': 'assistant', 
                'content': ai_response,
                'timestamp': datetime.now().isoformat(),
                'metadata': metadata or {}
            }
            
            data['conversations'].append(conversation)
            data['conversations'].append(assistant_conversation)
            
            # Keep only last 50 conversations
            data['conversations'] = data['conversations'][-50:]
            
            # Simple summary generation
            if len(data['conversations']) > 5:
                data['summary'] = f"User has had {len(data['conversations'])} conversations about financial topics"
            
            # Save to file
            with open(user_file, 'w') as f:
                json.dump(data, f, indent=2)
                
            # Extract basic preferences
            await self._extract_user_preferences(user_id, user_message, ai_response)
            
            return True
            
        except Exception as e:
            logger.error(f"Error adding conversation for user {user_id}: {e}")
            return False
    
    async def search_relevant_context(self, user_id: str, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Simple keyword search in conversations"""
        try:
            user_file = self._get_user_file(user_id)
            if not os.path.exists(user_file):
                return []
                
            with open(user_file, 'r') as f:
                data = json.load(f)
                
            # Simple keyword matching
            query_words = query.lower().split()
            relevant = []
            
            for conv in data.get('conversations', []):
                content = conv.get('content', '')
                text = content.lower()
                score = sum(1 for word in query_words if word in text)
                
                if score > 0:
                    relevant.append({
                        'content': content,
                        'role': conv.get('role', 'user'),
                        'score': score,
                        'metadata': conv.get('metadata', {})
                    })
            
            # Sort by score and return top results
            relevant.sort(key=lambda x: x['score'], reverse=True)
            return relevant[:limit]
            
        except Exception as e:
            logger.error(f"Error searching context for user {user_id}: {e}")
            return []
    
    async def update_user_preferences(self, user_id: str, preferences: Dict[str, Any]) -> bool:
        """Update user preferences"""
        try:
            profile = await self._get_or_create_user_profile(user_id)
            
            # Update profile with new preferences (same logic as main memory manager)
            if "risk_tolerance" in preferences:
                profile.risk_tolerance = preferences["risk_tolerance"]
            if "investment_experience" in preferences:
                profile.investment_experience = preferences["investment_experience"]
            if "interested_sectors" in preferences:
                profile.interested_sectors = preferences["interested_sectors"]
            if "watchlist" in preferences:
                profile.watchlist = preferences["watchlist"]
                
            profile.updated_at = datetime.now()
            self.user_profiles[user_id] = profile
            
            return True
            
        except Exception as e:
            logger.error(f"Error updating preferences for user {user_id}: {e}")
            return False
    
    async def get_user_profile(self, user_id: str) -> UserProfile:
        """Get user profile"""
        return await self._get_or_create_user_profile(user_id)
    
    async def _get_or_create_user_profile(self, user_id: str) -> UserProfile:
        """Get or create user profile"""
        if user_id in self.user_profiles:
            return self.user_profiles[user_id]
            
        # Try to load from file
        profile_file = os.path.join(self.memory_dir, f"profile_{user_id}.json")
        if os.path.exists(profile_file):
            try:
                with open(profile_file, 'r') as f:
                    data = json.load(f)
                    profile = UserProfile(**data)
                    self.user_profiles[user_id] = profile
                    return profile
            except Exception as e:
                logger.error(f"Error loading profile for {user_id}: {e}")
        
        # Create new profile
        profile = UserProfile(user_id=user_id)
        self.user_profiles[user_id] = profile
        
        # Save to file
        try:
            with open(profile_file, 'w') as f:
                json.dump(profile.dict(), f, indent=2, default=str)
        except Exception as e:
            logger.error(f"Error saving profile for {user_id}: {e}")
            
        return profile
    
    async def _extract_user_preferences(self, user_id: str, user_message: str, ai_response: str):
        """Extract user preferences using keyword matching"""
        # Same logic as main memory manager
        try:
            user_message_lower = user_message.lower()
            
            # Extract risk tolerance indicators
            risk_indicators = {
                "conservative": ["safe", "conservative", "low risk", "stable", "secure"],
                "moderate": ["moderate", "balanced", "medium risk", "reasonable"], 
                "aggressive": ["aggressive", "high risk", "growth", "risky", "volatile"]
            }
            
            detected_risk = None
            for risk_level, keywords in risk_indicators.items():
                if any(keyword in user_message_lower for keyword in keywords):
                    detected_risk = risk_level
                    break
                    
            # Extract sectors mentioned
            sectors = ["technology", "banking", "pharma", "fmcg", "auto", "energy", "metals", "realty"]
            mentioned_sectors = [sector for sector in sectors if sector in user_message_lower]
            
            # Update if we found something
            updates = {}
            if detected_risk:
                updates["risk_tolerance"] = detected_risk
            if mentioned_sectors:
                current_sectors = self.user_profiles.get(user_id, UserProfile(user_id=user_id)).interested_sectors
                updates["interested_sectors"] = list(set(current_sectors + mentioned_sectors))
                
            if updates:
                await self.update_user_preferences(user_id, updates)
                
        except Exception as e:
            logger.error(f"Error extracting preferences for user {user_id}: {e}")
    
    async def clear_user_memory(self, user_id: str) -> bool:
        """Clear user memory"""
        try:
            user_file = self._get_user_file(user_id)
            profile_file = os.path.join(self.memory_dir, f"profile_{user_id}.json")
            
            if os.path.exists(user_file):
                os.remove(user_file)
            if os.path.exists(profile_file):
                os.remove(profile_file)
                
            if user_id in self.user_profiles:
                del self.user_profiles[user_id]
                
            return True
        except Exception as e:
            logger.error(f"Error clearing memory for user {user_id}: {e}")
            return False