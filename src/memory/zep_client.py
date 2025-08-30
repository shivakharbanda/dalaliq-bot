"""
Zep client integration for conversation memory
"""
import os
import asyncio
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
from zep_python.client import AsyncZep
from zep_python.types import Message, Session, Memory
from zep_python.errors import BadRequestError, NotFoundError, ConflictError, InternalServerError

logger = logging.getLogger(__name__)

class FinancialMemoryClient:
    """Zep client wrapper for financial conversation memory"""
    
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or os.getenv("ZEP_API_KEY")
        if not self.api_key:
            raise ValueError("ZEP_API_KEY environment variable is required")
        
        # Initialize main Zep client
        base_url = os.getenv("ZEP_BASE_URL", "https://api.getzep.com")
        self.client = AsyncZep(base_url=base_url, api_key=self.api_key)
        
    async def create_user_session(self, user_id: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Create a new user session if it doesn't exist"""
        try:
            # Try to get existing session
            session = await self.client.memory.get_session(user_id)
            logger.info(f"Session already exists for user {user_id}")
            return True
        except (BadRequestError, NotFoundError, ConflictError, InternalServerError) as e:
            if "not found" in str(e).lower():
                try:
                    # Create new session
                    session_metadata = {
                        "user_type": "financial_advisory_user",
                        "created_at": datetime.now().isoformat(),
                        **(metadata or {})
                    }
                    
                    await self.client.memory.add_session(
                        session_id=user_id,
                        user_id=user_id,
                        metadata=session_metadata
                    )
                    logger.info(f"Created new session for user {user_id}")
                    return True
                except (BadRequestError, NotFoundError, ConflictError, InternalServerError) as create_error:
                    logger.error(f"Failed to create session for user {user_id}: {create_error}")
                    return False
            else:
                logger.error(f"Error checking session for user {user_id}: {e}")
                return False
    
    async def add_conversation(self, user_id: str, messages: List[Dict[str, str]], 
                             metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Add conversation messages to user's memory"""
        try:
            # Ensure session exists
            await self.create_user_session(user_id)
            
            # Convert to Zep Message format
            zep_messages = []
            for msg in messages:
                zep_messages.append(Message(
                    role=msg["role"],
                    content=msg["content"],
                    metadata=metadata or {}
                ))
            
            # Add messages to memory
            await self.client.memory.add(user_id, messages=zep_messages)
            logger.info(f"Added {len(messages)} messages to memory for user {user_id}")
            return True
            
        except (BadRequestError, NotFoundError, ConflictError, InternalServerError) as e:
            logger.error(f"Failed to add conversation for user {user_id}: {e}")
            return False
    
    async def get_user_memory(self, user_id: str, last_n_messages: int = 10) -> Optional[Memory]:
        """Get user's conversation memory"""
        try:
            memory = await self.client.memory.get(
                session_id=user_id,
                lastn=last_n_messages
            )
            return memory
        except (BadRequestError, NotFoundError, ConflictError, InternalServerError) as e:
            if "not found" in str(e).lower():
                logger.info(f"No memory found for user {user_id}")
                return None
            else:
                logger.error(f"Error getting memory for user {user_id}: {e}")
                return None
    
    async def get_session_info(self, user_id: str) -> Optional[Session]:
        """Get session information including facts and summary"""
        try:
            session = await self.client.memory.get_session(user_id)
            return session
        except (BadRequestError, NotFoundError, ConflictError, InternalServerError) as e:
            if "not found" in str(e).lower():
                logger.info(f"No session found for user {user_id}")
                return None
            else:
                logger.error(f"Error getting session for user {user_id}: {e}")
                return None
    
    async def update_session_metadata(self, user_id: str, metadata: Dict[str, Any]) -> bool:
        """Update session metadata"""
        try:
            await self.client.memory.update_session(
                session_id=user_id,
                metadata=metadata
            )
            logger.info(f"Updated session metadata for user {user_id}")
            return True
        except (BadRequestError, NotFoundError, ConflictError, InternalServerError) as e:
            logger.error(f"Failed to update session metadata for user {user_id}: {e}")
            return False
    
    async def search_memory(self, user_id: str, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Enhanced search using Zep's graph capabilities"""
        try:
            # First try semantic search on conversation content
            memory = await self.get_user_memory(user_id, last_n_messages=50)
            if not memory or not memory.messages:
                return []
            
            # Enhanced search using extracted entities and metadata
            query_lower = query.lower()
            scored_messages = []
            
            for msg in memory.messages:
                score = 0
                content = msg.content.lower()
                metadata = msg.metadata or {}
                
                # Basic content matching
                if query_lower in content:
                    score += 2
                
                # Entity-based matching for better graph relationships
                entities = metadata.get('entities', {})
                
                # Stock symbol matching
                if 'stocks' in entities:
                    query_stocks = self._extract_stock_symbols(query)
                    common_stocks = set(entities['stocks']) & set(query_stocks)
                    score += len(common_stocks) * 3
                
                # Concept matching
                if 'concepts' in entities:
                    query_concepts = self._extract_financial_concepts(query)
                    common_concepts = set(entities['concepts']) & set(query_concepts)
                    score += len(common_concepts) * 2
                
                # Sector matching
                if 'sectors' in entities:
                    query_sectors = self._extract_sectors(query)
                    common_sectors = set(entities['sectors']) & set(query_sectors)
                    score += len(common_sectors) * 1.5
                
                # Conversation type matching
                query_type = self._classify_conversation_type(query)
                if metadata.get('conversation_type') == query_type:
                    score += 1
                
                # Intent matching
                query_intent = self._determine_user_intent(query)
                if metadata.get('user_intent') == query_intent:
                    score += 1
                
                if score > 0:
                    scored_messages.append({
                        "content": msg.content,
                        "role": msg.role,
                        "metadata": metadata,
                        "score": score,
                        "matched_entities": {
                            "stocks": list(set(entities.get('stocks', [])) & set(self._extract_stock_symbols(query))),
                            "concepts": list(set(entities.get('concepts', [])) & set(self._extract_financial_concepts(query))),
                            "sectors": list(set(entities.get('sectors', [])) & set(self._extract_sectors(query)))
                        }
                    })
            
            # Sort by score and return top results
            scored_messages.sort(key=lambda x: x['score'], reverse=True)
            return scored_messages[:limit]
            
        except Exception as e:
            logger.error(f"Error in enhanced search for user {user_id}: {e}")
            # Fallback to simple recent messages
            memory = await self.get_user_memory(user_id, last_n_messages=limit)
            if memory and memory.messages:
                return [{"content": msg.content,
                        "role": msg.role, 
                        "metadata": msg.metadata or {},
                        "score": 0.5} for msg in memory.messages[-limit:]]
            return []
    
    async def delete_user_session(self, user_id: str) -> bool:
        """Delete user's session and all associated memory"""
        try:
            await self.client.memory.delete(user_id)
            logger.info(f"Deleted session for user {user_id}")
            return True
        except (BadRequestError, NotFoundError, ConflictError, InternalServerError) as e:
            logger.error(f"Failed to delete session for user {user_id}: {e}")
            return False

    async def get_user_context(self, user_id: str):
        """Get user context for compatibility with memory manager interface"""
        from .user_schemas import UserProfile, UserContext
        
        try:
            # Get session info and memory
            session = await self.get_session_info(user_id)
            memory = await self.get_user_memory(user_id)
            
            # Create basic user profile
            profile = UserProfile(user_id=user_id)
            
            # Add any session metadata to profile if available
            if session and session.metadata:
                # Update profile with any saved preferences
                pass
            
            # Create context with profile and conversation history
            context = UserContext(profile=profile)
            
            # Add recent conversation context if available
            if memory and memory.messages:
                context.recent_conversations = [
                    {"role": msg.role, "content": msg.content, "timestamp": datetime.now()} 
                    for msg in memory.messages[-10:]
                ]
            
            return context
            
        except Exception as e:
            logger.error(f"Error getting user context for {user_id}: {e}")
            # Return basic context on error
            profile = UserProfile(user_id=user_id)
            return UserContext(profile=profile)

    def _truncate_message(self, content: str, max_chars: int = 2400) -> str:
        """Intelligently truncate message content to fit within Zep limits"""
        if len(content) <= max_chars:
            return content
        
        # Try to truncate at sentence boundary
        truncated = content[:max_chars]
        last_period = truncated.rfind('.')
        last_newline = truncated.rfind('\n')
        
        # Use the latest boundary found
        cut_point = max(last_period, last_newline)
        if cut_point > max_chars * 0.8:  # Only use boundary if it's not too early
            return content[:cut_point + 1] + "\n\n[...analysis continues with key insights preserved]"
        else:
            return content[:max_chars] + "\n\n[...truncated for memory storage]"

    async def add_conversation(self, user_id: str, user_message: str, ai_response: str, metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Add conversation with enhanced graph metadata"""
        
        # Extract financial entities and facts for rich graph relationships
        enhanced_metadata = await self._create_enhanced_metadata(user_message, ai_response, metadata)
        
        # Check message sizes and intelligently compress while preserving key insights
        user_msg_len = len(user_message)
        ai_msg_len = len(ai_response)
        
        if user_msg_len > 2500 or ai_msg_len > 2500:
            logger.info(f"Large message detected (user: {user_msg_len}, ai: {ai_msg_len} chars), compressing for memory storage")
            # Intelligent compression instead of truncation
            user_message = await self._compress_financial_content(user_message)
            ai_response = await self._compress_financial_content(ai_response)
        
        # Create messages with rich metadata for graph relationships
        messages = [
            {"role": "user", "content": user_message},
            {"role": "assistant", "content": ai_response}
        ]
        
        # Add to memory with enhanced metadata
        success = await self.add_conversation_messages_old(user_id, messages, enhanced_metadata)
        
        # Extract and update session facts for graph relationships
        if success:
            await self._extract_and_update_facts(user_id, user_message, ai_response, enhanced_metadata)
        
        return success


    async def add_conversation_messages_old(self, user_id: str, messages: List[Dict[str, str]], 
                             metadata: Optional[Dict[str, Any]] = None) -> bool:
        """Add conversation messages to user's memory (original method)"""
        try:
            # Ensure session exists
            await self.create_user_session(user_id)
            
            # Convert to Zep Message format
            zep_messages = []
            for msg in messages:
                zep_messages.append(Message(
                    role=msg["role"],
                    content=msg["content"],
                    metadata=metadata or {}
                ))
            
            # Add messages to memory
            await self.client.memory.add(user_id, messages=zep_messages)
            logger.info(f"Added {len(messages)} messages to memory for user {user_id}")
            return True
            
        except (BadRequestError, NotFoundError, ConflictError, InternalServerError) as e:
            logger.error(f"Failed to add conversation for user {user_id}: {e}")
            return False

    async def search_relevant_context(self, user_id: str, query: str, limit: int = 3) -> List[Dict[str, Any]]:
        """Search for relevant context (compatibility method)"""
        return await self.search_memory(user_id, query, limit)

    async def update_user_preferences(self, user_id: str, preferences: Dict[str, Any]) -> bool:
        """Update user preferences in session metadata"""
        try:
            return await self.update_session_metadata(user_id, {"preferences": preferences})
        except Exception as e:
            logger.error(f"Error updating preferences for user {user_id}: {e}")
            return False

    async def get_user_profile(self, user_id: str):
        """Get user profile (compatibility method)"""
        from .user_schemas import UserProfile
        
        try:
            session = await self.get_session_info(user_id)
            profile = UserProfile(user_id=user_id)
            
            if session and session.metadata and "preferences" in session.metadata:
                # Load preferences into profile if available
                preferences = session.metadata["preferences"]
                # Update profile fields as needed
                
            return profile
        except Exception as e:
            logger.error(f"Error getting profile for user {user_id}: {e}")
            return UserProfile(user_id=user_id)

    async def clear_user_memory(self, user_id: str) -> bool:
        """Clear user memory (compatibility method)"""
        return await self.delete_user_session(user_id)
    
    async def _create_enhanced_metadata(self, user_message: str, ai_response: str, base_metadata: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create enhanced metadata for graph relationships"""
        import re
        from datetime import datetime
        
        metadata = base_metadata or {}
        
        # Extract financial entities
        stock_symbols = self._extract_stock_symbols(user_message + " " + ai_response)
        financial_concepts = self._extract_financial_concepts(user_message + " " + ai_response)
        sectors = self._extract_sectors(user_message + " " + ai_response)
        
        # Determine conversation type
        conversation_type = self._classify_conversation_type(user_message)
        
        # Create rich metadata for Zep's graph
        enhanced_metadata = {
            **metadata,
            "timestamp": datetime.now().isoformat(),
            "conversation_type": conversation_type,
            "entities": {
                "stocks": stock_symbols,
                "concepts": financial_concepts, 
                "sectors": sectors
            },
            "user_intent": self._determine_user_intent(user_message),
            "response_length": len(ai_response),
            "has_recommendation": "recommend" in ai_response.lower() or "suggest" in ai_response.lower(),
            "financial_keywords": self._extract_financial_keywords(user_message + " " + ai_response)
        }
        
        return enhanced_metadata
    
    def _extract_stock_symbols(self, text: str) -> List[str]:
        """Extract stock symbols from text"""
        import re
        # Pattern for Indian stock symbols (2-12 uppercase letters)
        symbols = re.findall(r'\b[A-Z]{2,12}\b', text.upper())
        # Filter out common words
        common_words = {'THE', 'AND', 'FOR', 'ARE', 'BUT', 'NOT', 'YOU', 'ALL', 'CAN', 'HAD', 'HER', 'WAS', 'ONE', 'OUR', 'OUT', 'DAY', 'GET', 'HAS', 'HIM', 'HIS', 'HOW', 'ITS', 'MAY', 'NEW', 'NOW', 'OLD', 'SEE', 'TWO', 'WHO', 'BOY', 'DID', 'LET', 'PUT', 'SAY', 'SHE', 'TOO', 'USE', 'RSI', 'SIP', 'EPS', 'ROE', 'MACD'}
        return [symbol for symbol in symbols if symbol not in common_words and len(symbol) >= 3]
    
    def _extract_financial_concepts(self, text: str) -> List[str]:
        """Extract financial concepts from text"""
        concepts = []
        concept_keywords = {
            'SIP': ['sip', 'systematic investment plan'],
            'RSI': ['rsi', 'relative strength index'],
            'MACD': ['macd', 'moving average convergence divergence'],
            'PE_RATIO': ['pe ratio', 'price to earnings'],
            'DIVIDEND': ['dividend', 'dividend yield'],
            'MUTUAL_FUND': ['mutual fund', 'mutual funds'],
            'PORTFOLIO': ['portfolio', 'diversification'],
            'RISK': ['risk', 'risk tolerance', 'risk management']
        }
        
        text_lower = text.lower()
        for concept, keywords in concept_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                concepts.append(concept)
        
        return concepts
    
    def _extract_sectors(self, text: str) -> List[str]:
        """Extract sector mentions from text"""
        sectors = []
        sector_keywords = {
            'TECHNOLOGY': ['tech', 'technology', 'it', 'software'],
            'BANKING': ['bank', 'banking', 'financial'],
            'PHARMA': ['pharma', 'pharmaceutical', 'healthcare'],
            'FMCG': ['fmcg', 'consumer goods'],
            'AUTO': ['auto', 'automobile', 'automotive'],
            'ENERGY': ['energy', 'oil', 'gas', 'petroleum'],
            'METALS': ['metals', 'steel', 'iron'],
            'REALTY': ['real estate', 'realty', 'property']
        }
        
        text_lower = text.lower()
        for sector, keywords in sector_keywords.items():
            if any(keyword in text_lower for keyword in keywords):
                sectors.append(sector)
        
        return sectors
    
    def _classify_conversation_type(self, user_message: str) -> str:
        """Classify the type of conversation"""
        message_lower = user_message.lower()
        
        if any(word in message_lower for word in ['explain', 'what is', 'how does', 'tell me about']):
            return 'educational'
        elif any(word in message_lower for word in ['buy', 'sell', 'invest', 'should i']):
            return 'investment_decision'
        elif any(word in message_lower for word in ['analysis', 'overview', 'research']):
            return 'stock_analysis'
        elif any(word in message_lower for word in ['/start', 'hello', 'hi']):
            return 'greeting'
        else:
            return 'general_query'
    
    def _determine_user_intent(self, user_message: str) -> str:
        """Determine user's intent from message"""
        message_lower = user_message.lower()
        
        if any(word in message_lower for word in ['learn', 'understand', 'explain']):
            return 'learning'
        elif any(word in message_lower for word in ['buy', 'invest', 'portfolio']):
            return 'investment'
        elif any(word in message_lower for word in ['price', 'current', 'live']):
            return 'market_data'
        else:
            return 'general'
    
    def _extract_financial_keywords(self, text: str) -> List[str]:
        """Extract important financial keywords for search"""
        keywords = []
        financial_terms = [
            'bull market', 'bear market', 'volatility', 'liquidity', 'market cap',
            'earnings', 'revenue', 'profit', 'loss', 'growth', 'valuation',
            'technical analysis', 'fundamental analysis', 'chart pattern',
            'support', 'resistance', 'trend', 'breakout'
        ]
        
        text_lower = text.lower()
        for term in financial_terms:
            if term in text_lower:
                keywords.append(term.replace(' ', '_').upper())
        
        return keywords
    
    async def _compress_financial_content(self, content: str) -> str:
        """Intelligently compress financial content while preserving key insights"""
        if len(content) <= 2500:
            return content
        
        # Preserve key financial data patterns
        import re
        
        # Extract and preserve key financial metrics
        financial_patterns = [
            r'₹[\d,]+\.?\d*',  # Price patterns
            r'\d+\.?\d*%',     # Percentage patterns  
            r'PE:\s*\d+\.?\d*', # PE ratios
            r'RSI:\s*\d+\.?\d*', # RSI values
            r'Revenue:\s*₹[\d,]+', # Revenue figures
        ]
        
        preserved_data = []
        for pattern in financial_patterns:
            matches = re.findall(pattern, content)
            preserved_data.extend(matches)
        
        # Compress by summarizing paragraphs but keeping key data
        paragraphs = content.split('\n\n')
        compressed_paragraphs = []
        current_length = 0
        
        for para in paragraphs:
            if current_length + len(para) < 2000:
                compressed_paragraphs.append(para)
                current_length += len(para)
            else:
                # Summarize this paragraph
                if any(data in para for data in preserved_data):
                    # Keep paragraphs with financial data
                    compressed_paragraphs.append(para[:200] + "...")
                else:
                    # Summarize narrative paragraphs
                    compressed_paragraphs.append(f"[Summary: {para[:100]}...]")
                break
        
        compressed = '\n\n'.join(compressed_paragraphs)
        
        # Always preserve key financial data at the end
        if preserved_data:
            compressed += f"\n\nKey Data: {', '.join(preserved_data[:10])}"
        
        return compressed
    
    async def _extract_and_update_facts(self, user_id: str, user_message: str, ai_response: str, metadata: Dict[str, Any]):
        """Extract facts and update session for better graph relationships"""
        try:
            # Extract investment preferences
            facts = {}
            
            # Risk tolerance indicators
            user_lower = user_message.lower()
            if any(word in user_lower for word in ['safe', 'conservative', 'low risk']):
                facts['risk_preference'] = 'conservative'
            elif any(word in user_lower for word in ['aggressive', 'high risk', 'growth']):
                facts['risk_preference'] = 'aggressive'
            elif any(word in user_lower for word in ['moderate', 'balanced']):
                facts['risk_preference'] = 'moderate'
            
            # Extract stocks of interest
            stocks = metadata.get('entities', {}).get('stocks', [])
            if stocks:
                facts['stocks_discussed'] = stocks
                facts['last_stock_query'] = stocks[0] if stocks else None
            
            # Extract learning topics
            concepts = metadata.get('entities', {}).get('concepts', [])
            if concepts:
                facts['concepts_learned'] = concepts
            
            # Update session metadata with extracted facts
            if facts:
                from datetime import datetime
                await self.update_session_metadata(user_id, {
                    'extracted_facts': facts,
                    'last_interaction_type': metadata.get('conversation_type'),
                    'updated_at': datetime.now().isoformat()
                })
                
        except Exception as e:
            logger.error(f"Error extracting facts for user {user_id}: {e}")