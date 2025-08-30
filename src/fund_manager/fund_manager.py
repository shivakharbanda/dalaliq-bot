"""
Core fund manager AI engine for conversational financial advice
"""
import logging
from typing import Dict, List, Optional, Any
import json

from openai import AsyncOpenAI
from memory.memory_manager import ConversationMemoryManager
from .smart_profiler import AIUserProfiler
from .prompts import (
    FUND_MANAGER_SYSTEM_PROMPT, 
    EDUCATIONAL_SNIPPETS,
)

from utils.constants import CONSTANTS

logger = logging.getLogger(__name__)

class FundManagerAI:
    """AI-powered fund manager for personalized investment advice"""
    
    def __init__(self, openai_api_key: Optional[str] = None):
        self.openai_api_key = CONSTANTS.OPENAI_API_KEY
        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY environment variable is required")
            
        self.client = AsyncOpenAI(api_key=self.openai_api_key)
        self.memory_manager = ConversationMemoryManager()
        self.user_profiler = AIUserProfiler(self.memory_manager, self.openai_api_key)
        
        # Configuration
        self.model = "gpt-4-turbo-preview"
        self.max_tokens = 1000
        self.temperature = 0.7
        
    async def generate_response(self, user_id: str, user_query: str, 
                              technical_analysis: Optional[Dict[str, Any]] = None,
                              metadata: Optional[Dict[str, Any]] = None) -> str:
        """Generate intelligent, personalized fund manager response"""
        try:
            # Get AI-powered user insights
            user_insights_context = await self.user_profiler.generate_personalized_response_context(
                user_id, user_query
            )
            
            # Get user context from memory for compatibility
            user_context = await self.memory_manager.get_user_context(user_id)
            
            # Ensure technical_analysis is properly formatted
            if technical_analysis is None:
                technical_analysis = {}
            
            # Create enhanced prompt with AI insights
            enhanced_prompt = await self._create_intelligent_prompt(
                user_query, technical_analysis, user_insights_context, user_context
            )
            
            # Generate AI response
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": await self._create_personalized_system_prompt(user_insights_context)},
                    {"role": "user", "content": enhanced_prompt}
                ],
                max_tokens=self.max_tokens,
                temperature=self.temperature
            )
            
            ai_response = response.choices[0].message.content
            
            # Add intelligent suggestions based on user profile
            ai_response = await self._enhance_response_with_intelligence(
                ai_response, user_insights_context, user_query
            )
            
            # Save conversation to memory
            conversation_metadata = {
                "technical_analysis_provided": technical_analysis is not None,
                "stocks_mentioned": self._extract_stock_symbols(user_query),
                "query_type": self._classify_query_type(user_query),
                "intelligence_confidence": user_insights_context.get("confidence_level", 0.5),
                **(metadata or {})
            }
            
            await self.memory_manager.add_conversation(
                user_id, user_query, ai_response, conversation_metadata
            )
            
            # Update user profile based on this interaction
            await self.user_profiler.update_insights_from_interaction(
                user_id, user_query, ai_response, conversation_metadata
            )
            
            return ai_response
            
        except Exception as e:
            logger.error(f"Error generating response for user {user_id}: {e}")
            logger.error(f"Technical analysis data: {technical_analysis}")
            logger.error(f"User query: {user_query}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return self._get_fallback_response()
    
    async def get_quick_analysis(self, user_id: str, symbol: str, 
                               technical_data: Dict[str, Any]) -> str:
        """Generate quick technical analysis summary"""
        try:
            user_context = await self.memory_manager.get_user_context(user_id)
            
            quick_prompt = f"""
            Provide a brief technical analysis for {symbol} based on this data:
            {json.dumps(technical_data, indent=2)}
            
            User Profile: {user_context.profile.risk_tolerance} risk tolerance, 
            {user_context.profile.investment_experience} experience level.
            
            Format: 1-2 sentences with key signal and risk warning.
            """
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": FUND_MANAGER_SYSTEM_PROMPT},
                    {"role": "user", "content": quick_prompt}
                ],
                max_tokens=200,
                temperature=0.5
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"Error generating quick analysis for {symbol}: {e}")
            return f"Unable to analyze {symbol} right now. Please try again later."
    
    async def handle_greeting(self, user_id: str) -> str:
        """Handle user greeting with personalized welcome"""
        try:
            user_context = await self.memory_manager.get_user_context(user_id)
            
            # Check if returning user
            if user_context.recent_conversations:
                greeting_prompt = f"""
                Welcome back a returning user with profile:
                - Risk tolerance: {user_context.profile.risk_tolerance}
                - Experience: {user_context.profile.investment_experience}
                - Watchlist: {user_context.profile.watchlist[:3] if user_context.profile.watchlist else 'None'}
                
                Provide a warm, personalized welcome and ask about their current interests.
                Keep it brief (2-3 sentences).
                """
            else:
                greeting_prompt = """
                Welcome a new user to your financial advisory service.
                Introduce yourself as FinanceGuru, explain what you can help with,
                and ask about their investment interests or experience.
                Keep it friendly and approachable (2-3 sentences).
                """
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": FUND_MANAGER_SYSTEM_PROMPT},
                    {"role": "user", "content": greeting_prompt}
                ],
                max_tokens=150,
                temperature=0.8
            )
            
            greeting_response = response.choices[0].message.content
            
            # Save greeting interaction
            await self.memory_manager.add_conversation(
                user_id, "/start", greeting_response, {"interaction_type": "greeting"}
            )
            
            return greeting_response
            
        except Exception as e:
            logger.error(f"Error generating greeting for user {user_id}: {e}")
            return "Hello! I'm FinanceGuru, your personal investment advisor. How can I help you with your investments today? 📈"
    
    async def explain_concept(self, user_id: str, concept: str) -> str:
        """Explain financial concepts based on user's experience level"""
        try:
            user_context = await self.memory_manager.get_user_context(user_id)
            
            explain_prompt = f"""
            Explain the concept "{concept}" to a user with {user_context.profile.investment_experience} experience level.
            
            Adjust complexity appropriately:
            - Beginner: Very simple terms, analogies, examples
            - Intermediate: Moderate detail, some technical terms
            - Advanced: Comprehensive explanation, advanced concepts
            
            Include practical application in Indian markets where relevant.
            """
            
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": FUND_MANAGER_SYSTEM_PROMPT},
                    {"role": "user", "content": explain_prompt}
                ],
                max_tokens=500,
                temperature=0.6
            )
            
            explanation = response.choices[0].message.content
            
            await self.memory_manager.add_conversation(
                user_id, f"Explain {concept}", explanation, 
                {"interaction_type": "education", "concept": concept}
            )
            
            return explanation
            
        except Exception as e:
            logger.error(f"Error explaining concept {concept} for user {user_id}: {e}")
            return f"I'd be happy to explain {concept}, but I'm having technical difficulties right now. Please try again!"
    
    def _add_educational_content(self, response: str, query: str, user_context) -> str:
        """Add relevant educational snippets to response"""
        query_lower = query.lower()
        
        # Only add educational content for beginners
        if user_context.profile.investment_experience != "beginner":
            return response
        
        # Check if educational content would be helpful
        for concept, snippet in EDUCATIONAL_SNIPPETS.items():
            if concept.replace("_", " ") in query_lower or concept in query_lower:
                return response + "\n\n" + snippet
        
        return response
    
    def _extract_stock_symbols(self, text: str) -> List[str]:
        """Extract potential stock symbols from text"""
        import re
        # Simple pattern for Indian stock symbols
        symbols = re.findall(r'\b[A-Z]{2,12}\b', text.upper())
        # Filter out common words that aren't stock symbols
        common_words = {'THE', 'AND', 'FOR', 'ARE', 'BUT', 'NOT', 'YOU', 'ALL', 'CAN', 'HAD', 'HER', 'WAS', 'ONE', 'OUR', 'OUT', 'DAY', 'GET', 'HAS', 'HIM', 'HIS', 'HOW', 'ITS', 'MAY', 'NEW', 'NOW', 'OLD', 'SEE', 'TWO', 'WHO', 'BOY', 'DID', 'ITS', 'LET', 'PUT', 'SAY', 'SHE', 'TOO', 'USE'}
        return [symbol for symbol in symbols if symbol not in common_words and len(symbol) >= 3]
    
    def _classify_query_type(self, query: str) -> str:
        """Classify the type of query"""
        query_lower = query.lower()
        
        if any(word in query_lower for word in ['buy', 'sell', 'invest', 'should i']):
            return 'investment_decision'
        elif any(word in query_lower for word in ['explain', 'what is', 'how does', 'tell me about']):
            return 'education'
        elif any(word in query_lower for word in ['analysis', 'technical', 'chart', 'rsi', 'macd']):
            return 'technical_analysis'
        elif any(word in query_lower for word in ['market', 'sector', 'trend', 'outlook']):
            return 'market_overview'
        else:
            return 'general_query'
    
    def _get_fallback_response(self) -> str:
        """Fallback response when AI fails"""
        return """I'm experiencing some technical difficulties right now. 
        
Let me try to help you with your investment query in a moment. In the meantime, here are some general guidelines:

• Always diversify your investments across sectors
• Consider your risk tolerance before making decisions  
• Long-term investing typically outperforms short-term trading
• Never invest money you can't afford to lose

Please try your question again, and I'll do my best to provide detailed analysis! 📈"""
    
    async def _create_personalized_system_prompt(self, user_insights_context: Dict[str, Any]) -> str:
        """Create a personalized system prompt based on user intelligence"""
        
        user_profile = user_insights_context.get("user_profile", {})
        risk_tolerance = user_profile.get("risk_tolerance", 0.5)
        knowledge_level = user_profile.get("knowledge_level", 0.3)
        preferred_style = user_profile.get("preferred_style", "balanced")
        
        base_prompt = """You are FinanceGuru, an AI financial advisor specializing in Indian markets. 
You provide personalized investment advice based on each user's unique profile and needs."""
        
        # Add risk-appropriate guidance
        if risk_tolerance < 0.3:
            base_prompt += "\n\nThis user prefers conservative, low-risk investments. Emphasize stability, capital preservation, and established companies."
        elif risk_tolerance > 0.7:
            base_prompt += "\n\nThis user is comfortable with higher risks for potential higher returns. You can discuss growth stocks and emerging opportunities."
        
        # Add knowledge-appropriate communication
        if knowledge_level < 0.4:
            base_prompt += "\n\nThis user is still learning about investing. Explain concepts clearly and avoid complex jargon. Include educational context."
        elif knowledge_level > 0.7:
            base_prompt += "\n\nThis user has advanced investment knowledge. You can use technical terms and provide detailed analysis."
        
        # Add style preferences
        if preferred_style == "educational":
            base_prompt += "\n\nThis user values learning. Include explanations of concepts and reasoning behind recommendations."
        elif preferred_style == "concise":
            base_prompt += "\n\nThis user prefers brief, direct answers. Be concise while maintaining helpfulness."
        
        base_prompt += "\n\nAlways provide specific, actionable advice tailored to the Indian market context."
        
        return base_prompt
    
    async def _create_intelligent_prompt(self, user_query: str, technical_analysis: Dict, 
                                       user_insights_context: Dict, user_context) -> str:
        """Create an intelligent prompt incorporating user insights and technical analysis"""
        
        prompt_parts = []
        
        # Check if this is a follow-up question
        is_followup = technical_analysis and technical_analysis.get("previous_ai_analysis")
        
        if is_followup:
            # For follow-up questions, provide enhanced context
            symbol = technical_analysis.get("symbol", "the stock")
            previous_analysis = technical_analysis.get("previous_ai_analysis", "")
            
            prompt_parts.append(f"FOLLOW-UP QUESTION CONTEXT:")
            prompt_parts.append(f"User is asking a follow-up question about {symbol}")
            prompt_parts.append(f"User Query: {user_query}")
            prompt_parts.append(f"\nPREVIOUS AI ANALYSIS PROVIDED TO USER:")
            prompt_parts.append(f"{previous_analysis}")
            
            # Clean technical analysis (remove the previous_ai_analysis to avoid duplication)
            clean_technical_analysis = {k: v for k, v in technical_analysis.items() 
                                      if k not in ["previous_ai_analysis", "followup_context"]}
            
            if clean_technical_analysis:
                prompt_parts.append(f"\nORIGINAL TECHNICAL DATA:")
                prompt_parts.append(f"{json.dumps(clean_technical_analysis, indent=2)}")
            
            prompt_parts.append(f"\nINSTRUCTIONS:")
            prompt_parts.append(f"The user is asking a follow-up question about the analysis you already provided.")
            prompt_parts.append(f"Reference your previous analysis when relevant, but focus on answering their specific question.")
            prompt_parts.append(f"Be direct and specific - they already have the background context.")
            
        else:
            # Regular query handling
            prompt_parts.append(f"User Query: {user_query}")
            
            # Add technical analysis if available
            if technical_analysis:
                prompt_parts.append(f"\nTechnical Analysis Data:\n{json.dumps(technical_analysis, indent=2)}")
        
        # Add personalized context from AI insights (for both follow-up and regular queries)
        behavioral_guidance = user_insights_context.get("behavioral_guidance", [])
        if behavioral_guidance:
            prompt_parts.append(f"\nPersonalized Behavioral Guidance:\n" + "\n".join(f"- {guide}" for guide in behavioral_guidance))
        
        suggestions = user_insights_context.get("personalized_suggestions", [])
        if suggestions and not is_followup:  # Don't repeat suggestions for follow-ups
            prompt_parts.append(f"\nPersonalized Suggestions to Consider:\n" + "\n".join(f"- {sug}" for sug in suggestions))
        
        learning_opportunities = user_insights_context.get("educational_opportunities", [])
        if learning_opportunities and not is_followup:  # Don't repeat learning for follow-ups
            prompt_parts.append(f"\nLearning Opportunities for User:\n" + "\n".join(f"- {opp}" for opp in learning_opportunities))
        
        # Add conversation context (less relevant for follow-ups since we have the previous analysis)
        if user_context.recent_conversations and not is_followup:
            recent_context = user_context.recent_conversations[-3:]  # Last 3 exchanges
            context_text = "\n".join([f"{conv.get('role', 'user')}: {conv.get('content', '')[:100]}..." 
                                    for conv in recent_context])
            prompt_parts.append(f"\nRecent Conversation Context:\n{context_text}")
        
        if is_followup:
            prompt_parts.append("\nProvide a focused response to their follow-up question, building on the analysis already provided.")
        else:
            prompt_parts.append("\nProvide a comprehensive, personalized response that addresses the user's query while incorporating their profile insights.")
        
        return "\n".join(prompt_parts)
    
    async def _enhance_response_with_intelligence(self, ai_response: str, 
                                                user_insights_context: Dict, user_query: str) -> str:
        """Enhance AI response with intelligent suggestions and guidance"""
        
        enhanced_response = ai_response
        
        # Add personalized suggestions if confidence is high enough
        confidence = user_insights_context.get("confidence_level", 0.0)
        if confidence > 0.6:
            suggestions = user_insights_context.get("personalized_suggestions", [])
            if suggestions and len(suggestions) > 0:
                enhanced_response += "\n\n**💡 Personalized Suggestions Based on Your Profile:**\n"
                for i, suggestion in enumerate(suggestions[:2], 1):  # Limit to 2 suggestions
                    enhanced_response += f"{i}. {suggestion}\n"
        
        # Add behavioral guidance if relevant
        behavioral_guidance = user_insights_context.get("behavioral_guidance", [])
        if behavioral_guidance and any(word in user_query.lower() for word in ["buy", "sell", "invest", "decision"]):
            enhanced_response += "\n\n**🎯 Behavioral Insight:**\n"
            enhanced_response += f"• {behavioral_guidance[0]}\n"  # Add first guidance
        
        # Add learning opportunity if user seems to be learning
        if any(word in user_query.lower() for word in ["explain", "what is", "how", "why"]):
            learning_opportunities = user_insights_context.get("educational_opportunities", [])
            if learning_opportunities:
                enhanced_response += "\n\n**📚 Continue Learning:**\n"
                enhanced_response += f"• {learning_opportunities[0]}\n"
        
        return enhanced_response

    async def get_conversation_summary(self, user_id: str) -> str:
        """Get a summary of user's conversation history"""
        try:
            user_context = await self.memory_manager.get_user_context(user_id)
            return user_context.conversation_summary or "No previous conversations"
        except Exception as e:
            logger.error(f"Error getting conversation summary for user {user_id}: {e}")
            return "Unable to retrieve conversation history"
    
    async def get_user_profile_summary(self, user_id: str) -> str:
        """Get an intelligent summary of the user's investment profile"""
        try:
            return await self.user_profiler.get_user_summary(user_id)
        except Exception as e:
            logger.error(f"Error getting user profile summary for {user_id}: {e}")
            return "Building user profile from conversations..."