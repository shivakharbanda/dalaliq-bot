"""
AI-powered dynamic user intelligence system using OpenAI for pattern recognition
"""
import logging
import json
from typing import Dict, List, Any
from datetime import datetime
from dataclasses import dataclass

from openai import AsyncOpenAI
from memory.memory_manager import ConversationMemoryManager

logger = logging.getLogger(__name__)

@dataclass
class UserInsights:
    user_id: str
    personality_profile: Dict[str, float]  # AI-generated personality traits
    investment_style: Dict[str, float]  # AI-detected investment preferences
    knowledge_level: Dict[str, float]  # AI-assessed knowledge in different areas
    behavioral_patterns: List[str]  # AI-identified patterns
    preferences: Dict[str, Any]  # AI-extracted preferences
    concerns: List[str]  # AI-identified user concerns
    confidence: float  # Overall confidence in the analysis
    last_updated: datetime

class AIUserProfiler:
    """AI-powered user profiling system that learns from conversations"""
    
    def __init__(self, memory_manager: ConversationMemoryManager, openai_api_key: str):
        self.memory_manager = memory_manager
        self.client = AsyncOpenAI(api_key=openai_api_key)
        self.user_insights_cache: Dict[str, UserInsights] = {}
        
    async def analyze_user_from_conversations(self, user_id: str) -> UserInsights:
        """Use AI to analyze user from their conversation history"""
        
        # Check cache
        if user_id in self.user_insights_cache:
            cached = self.user_insights_cache[user_id]
            if (datetime.now() - cached.last_updated).total_seconds() < 1800:  # 30min cache
                return cached
        
        try:
            # Get user's conversation history
            user_context = await self.memory_manager.get_user_context(user_id)
            
            if not user_context.recent_conversations:
                return self._create_default_insights(user_id)
            
            # Extract just the user messages for analysis
            user_messages = []
            for conv in user_context.recent_conversations[-20:]:  # Last 20 exchanges
                if conv.get("role") == "user":
                    user_messages.append(conv.get("content", ""))
            
            if not user_messages:
                return self._create_default_insights(user_id)
            
            # Use AI to analyze the user
            analysis_prompt = self._create_analysis_prompt(user_messages)
            
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are an expert financial psychologist who analyzes investor behavior and preferences from conversation patterns."},
                    {"role": "user", "content": analysis_prompt}
                ],
                temperature=0.3,
                max_tokens=1000
            )
            
            # Parse AI response
            insights = self._parse_ai_analysis(response.choices[0].message.content, user_id)
            
            # Cache the results
            self.user_insights_cache[user_id] = insights
            
            return insights
            
        except Exception as e:
            logger.error(f"Error analyzing user {user_id}: {e}")
            return self._create_default_insights(user_id)
    
    def _create_analysis_prompt(self, user_messages: List[str]) -> str:
        """Create a dynamic prompt for AI analysis"""
        
        messages_text = "\n".join([f"Message {i+1}: {msg}" for i, msg in enumerate(user_messages)])
        
        return f"""
Analyze this investor's conversation history and provide a psychological/behavioral profile.

CONVERSATION HISTORY:
{messages_text}

Please analyze and respond with ONLY a valid JSON object containing:

{{
    "personality_profile": {{
        "risk_tolerance": 0.0-1.0,
        "confidence_level": 0.0-1.0, 
        "analytical_thinking": 0.0-1.0,
        "emotional_stability": 0.0-1.0,
        "learning_orientation": 0.0-1.0
    }},
    "investment_style": {{
        "value_investing": 0.0-1.0,
        "growth_investing": 0.0-1.0,
        "income_focus": 0.0-1.0,
        "speculation": 0.0-1.0,
        "long_term_focus": 0.0-1.0
    }},
    "knowledge_level": {{
        "basic_investing": 0.0-1.0,
        "technical_analysis": 0.0-1.0,
        "fundamental_analysis": 0.0-1.0,
        "market_dynamics": 0.0-1.0,
        "portfolio_management": 0.0-1.0
    }},
    "behavioral_patterns": [
        "list of observed behavioral patterns as strings"
    ],
    "preferences": {{
        "communication_style": "detailed/concise/educational",
        "sectors_of_interest": ["sector1", "sector2"],
        "information_depth": "beginner/intermediate/advanced"
    }},
    "concerns": [
        "list of main investment concerns or fears"
    ],
    "confidence": 0.0-1.0
}}

Base your analysis on conversation tone, questions asked, investment topics discussed, and behavioral cues.
"""

    def _parse_ai_analysis(self, ai_response: str, user_id: str) -> UserInsights:
        """Parse AI analysis response into UserInsights"""
        
        try:
            # Extract JSON from response
            response_text = ai_response.strip()
            if response_text.startswith("```json"):
                response_text = response_text[7:]
            if response_text.endswith("```"):
                response_text = response_text[:-3]
            
            analysis = json.loads(response_text)
            
            return UserInsights(
                user_id=user_id,
                personality_profile=analysis.get("personality_profile", {}),
                investment_style=analysis.get("investment_style", {}),
                knowledge_level=analysis.get("knowledge_level", {}),
                behavioral_patterns=analysis.get("behavioral_patterns", []),
                preferences=analysis.get("preferences", {}),
                concerns=analysis.get("concerns", []),
                confidence=analysis.get("confidence", 0.5),
                last_updated=datetime.now()
            )
            
        except (json.JSONDecodeError, KeyError) as e:
            logger.error(f"Error parsing AI analysis for user {user_id}: {e}")
            logger.error(f"AI response was: {ai_response}")
            return self._create_default_insights(user_id)
    
    def _create_default_insights(self, user_id: str) -> UserInsights:
        """Create default insights for new users"""
        return UserInsights(
            user_id=user_id,
            personality_profile={
                "risk_tolerance": 0.5,
                "confidence_level": 0.5,
                "analytical_thinking": 0.5,
                "emotional_stability": 0.5,
                "learning_orientation": 0.7
            },
            investment_style={
                "value_investing": 0.3,
                "growth_investing": 0.4,
                "income_focus": 0.3,
                "speculation": 0.2,
                "long_term_focus": 0.6
            },
            knowledge_level={
                "basic_investing": 0.4,
                "technical_analysis": 0.2,
                "fundamental_analysis": 0.3,
                "market_dynamics": 0.3,
                "portfolio_management": 0.2
            },
            behavioral_patterns=[],
            preferences={
                "communication_style": "educational",
                "sectors_of_interest": [],
                "information_depth": "intermediate"
            },
            concerns=[],
            confidence=0.3,
            last_updated=datetime.now()
        )
    
    async def generate_personalized_response_context(self, user_id: str, current_query: str) -> Dict[str, Any]:
        """Generate context for personalized AI responses"""
        
        insights = await self.analyze_user_from_conversations(user_id)
        
        # Create context for the AI fund manager
        context = {
            "user_profile": {
                "risk_tolerance": insights.personality_profile.get("risk_tolerance", 0.5),
                "knowledge_level": max(insights.knowledge_level.values()) if insights.knowledge_level else 0.3,
                "preferred_style": insights.preferences.get("communication_style", "balanced"),
                "investment_focus": max(insights.investment_style.items(), key=lambda x: x[1])[0] if insights.investment_style else "balanced"
            },
            "behavioral_guidance": self._generate_behavioral_guidance(insights),
            "personalized_suggestions": await self._generate_smart_suggestions(insights, current_query),
            "educational_opportunities": self._suggest_learning_areas(insights),
            "confidence_level": insights.confidence
        }
        
        return context
    
    def _generate_behavioral_guidance(self, insights: UserInsights) -> List[str]:
        """Generate behavioral guidance based on AI-detected patterns"""
        
        guidance = []
        
        # Risk tolerance guidance
        risk_tolerance = insights.personality_profile.get("risk_tolerance", 0.5)
        if risk_tolerance < 0.3:
            guidance.append("Consider focusing on stability and capital preservation")
        elif risk_tolerance > 0.7:
            guidance.append("Remember to balance high-growth potential with risk management")
        
        # Emotional stability guidance
        emotional_stability = insights.personality_profile.get("emotional_stability", 0.5)
        if emotional_stability < 0.4:
            guidance.append("Consider setting up systematic investment plans to reduce emotional decision-making")
        
        # Add specific behavioral pattern guidance
        for pattern in insights.behavioral_patterns:
            if "panic" in pattern.lower():
                guidance.append("Consider pre-setting investment rules to avoid emotional decisions during market volatility")
            elif "overconfident" in pattern.lower():
                guidance.append("Regular portfolio review and diversification can help manage concentration risks")
        
        return guidance
    
    async def _generate_smart_suggestions(self, insights: UserInsights, current_query: str) -> List[str]:
        """AI-generated smart suggestions based on user profile and current query"""
        
        try:
            # Create fallback suggestions based on profile
            fallback_suggestions = []
            
            if insights.personality_profile.get('risk_tolerance', 0.5) < 0.4:
                fallback_suggestions.extend([
                    "Consider blue-chip stocks for stability",
                    "Look into dividend-paying companies for regular income"
                ])
            elif insights.personality_profile.get('risk_tolerance', 0.5) > 0.6:
                fallback_suggestions.extend([
                    "Explore growth stocks in emerging sectors",
                    "Consider small-cap stocks for higher potential returns"
                ])
            else:
                fallback_suggestions.extend([
                    "Balance your portfolio with both growth and value stocks",
                    "Consider diversifying across multiple sectors"
                ])
            
            # Try to generate AI suggestions
            suggestion_prompt = f"""
Based on this user's investment profile and current query, provide exactly 2 personalized recommendations.

USER PROFILE:
- Risk Tolerance: {insights.personality_profile.get('risk_tolerance', 0.5):.1f}
- Investment Style: {max(insights.investment_style.items(), key=lambda x: x[1])[0] if insights.investment_style else 'balanced'}
- Knowledge Level: {max(insights.knowledge_level.items(), key=lambda x: x[1])[0] if insights.knowledge_level else 'intermediate'}
- Main Concerns: {', '.join(insights.concerns) if insights.concerns else 'None specified'}

CURRENT QUERY: {current_query}

Respond with ONLY a JSON array containing exactly 2 specific, actionable suggestions.
Format: ["suggestion 1", "suggestion 2"]

Do not include any other text or explanation.
"""
            
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You respond with only JSON arrays of investment suggestions. No other text."},
                    {"role": "user", "content": suggestion_prompt}
                ],
                temperature=0.3,
                max_tokens=150
            )
            
            suggestions_text = response.choices[0].message.content.strip()
            
            # Clean up response - remove any markdown formatting
            if suggestions_text.startswith("```json"):
                suggestions_text = suggestions_text[7:]
            if suggestions_text.endswith("```"):
                suggestions_text = suggestions_text[:-3]
            suggestions_text = suggestions_text.strip()
            
            # Validate that it starts with [ and ends with ]
            if not (suggestions_text.startswith('[') and suggestions_text.endswith(']')):
                logger.warning(f"Invalid JSON format from AI: {suggestions_text}")
                return fallback_suggestions[:2]
            
            suggestions = json.loads(suggestions_text)
            
            if isinstance(suggestions, list) and len(suggestions) >= 1:
                return suggestions[:2]  # Return first 2 suggestions
            else:
                return fallback_suggestions[:2]
            
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error in smart suggestions: {e}")
            logger.error(f"Response text was: {suggestions_text if 'suggestions_text' in locals() else 'Not available'}")
            return fallback_suggestions[:2]
        except Exception as e:
            logger.error(f"Error generating smart suggestions: {e}")
            return fallback_suggestions[:2]
    
    def _suggest_learning_areas(self, insights: UserInsights) -> List[str]:
        """Suggest learning areas based on knowledge gaps"""
        
        learning_areas = []
        knowledge = insights.knowledge_level
        
        if not knowledge:
            return ["Start with basic investment fundamentals", "Learn about different asset classes"]
        
        # Find areas with lowest scores
        sorted_knowledge = sorted(knowledge.items(), key=lambda x: x[1])
        
        learning_map = {
            "basic_investing": "Investment fundamentals and market basics",
            "technical_analysis": "Chart reading and technical indicators",
            "fundamental_analysis": "Company valuation and financial analysis", 
            "market_dynamics": "Market cycles and economic factors",
            "portfolio_management": "Asset allocation and portfolio optimization"
        }
        
        for area, score in sorted_knowledge[:3]:
            if score < 0.6:  # Below 60% understanding
                learning_areas.append(learning_map.get(area, f"Learn more about {area}"))
        
        return learning_areas
    
    async def update_insights_from_interaction(self, user_id: str, user_message: str, ai_response: str, metadata: Dict[str, Any]):
        """Update user insights based on new interaction"""
        
        # Clear cache to force refresh
        if user_id in self.user_insights_cache:
            del self.user_insights_cache[user_id]
        
        # For now, just clear cache. In production, you might want to:
        # 1. Incrementally update insights
        # 2. Use streaming analysis for real-time updates
        # 3. Weight recent interactions more heavily
        
        logger.info(f"Cleared insights cache for user {user_id} - will refresh on next analysis")
    
    async def get_user_summary(self, user_id: str) -> str:
        """Get a human-readable summary of the user's profile"""
        
        insights = await self.analyze_user_from_conversations(user_id)
        
        # Create a fallback summary based on the data we have
        fallback_summary = self._create_fallback_summary(insights)
        
        # Try to generate AI summary
        try:
            # Create a simplified profile for the AI
            simplified_profile = {
                "risk_tolerance": insights.personality_profile.get('risk_tolerance', 0.5) if insights.personality_profile else 0.5,
                "investment_style": max(insights.investment_style.items(), key=lambda x: x[1])[0] if insights.investment_style else 'balanced',
                "knowledge_level": max(insights.knowledge_level.items(), key=lambda x: x[1])[0] if insights.knowledge_level else 'intermediate',
                "behavioral_patterns": insights.behavioral_patterns[:3],  # First 3 patterns
                "confidence": insights.confidence
            }
            
            summary_prompt = f"""
Create a brief, professional summary of this investor's profile in 2-3 sentences:

Risk Tolerance: {simplified_profile['risk_tolerance']:.1f}/1.0
Investment Style: {simplified_profile['investment_style']}
Knowledge Level: {simplified_profile['knowledge_level']}
Behavioral Patterns: {', '.join(simplified_profile['behavioral_patterns']) if simplified_profile['behavioral_patterns'] else 'None observed'}
Analysis Confidence: {simplified_profile['confidence']:.1f}/1.0

Write a professional summary describing this investor's style, knowledge level, and key characteristics.
Focus on their strengths and preferences. Keep it positive and constructive.
"""
            
            response = await self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You write brief, professional investor profile summaries. Be positive and constructive."},
                    {"role": "user", "content": summary_prompt}
                ],
                temperature=0.4,
                max_tokens=120
            )
            
            ai_summary = response.choices[0].message.content.strip()
            
            # Validate the response isn't empty or too short
            if len(ai_summary) > 20:
                return ai_summary
            else:
                return fallback_summary
            
        except Exception as e:
            logger.error(f"Error generating user summary: {e}")
            return fallback_summary
    
    def _create_fallback_summary(self, insights: UserInsights) -> str:
        """Create a fallback summary based on available data"""
        
        summary_parts = []
        
        # Risk assessment
        if insights.personality_profile:
            risk_tolerance = insights.personality_profile.get('risk_tolerance', 0.5)
            if risk_tolerance < 0.4:
                summary_parts.append("This investor prefers conservative, low-risk investments")
            elif risk_tolerance > 0.6:
                summary_parts.append("This investor is comfortable with higher-risk, growth-oriented investments")
            else:
                summary_parts.append("This investor takes a balanced approach to risk and return")
        
        # Knowledge level
        if insights.knowledge_level:
            max_knowledge = max(insights.knowledge_level.values())
            if max_knowledge < 0.4:
                summary_parts.append("and is still building their investment knowledge")
            elif max_knowledge > 0.6:
                summary_parts.append("and demonstrates solid investment knowledge")
            else:
                summary_parts.append("and has intermediate investment knowledge")
        
        # Investment style
        if insights.investment_style:
            top_style = max(insights.investment_style.items(), key=lambda x: x[1])[0]
            style_name = top_style.replace('_', ' ').title()
            summary_parts.append(f"with a preference for {style_name.lower()} strategies")
        
        if summary_parts:
            return '. '.join(summary_parts) + "."
        else:
            return f"This investor is actively learning about markets and building their investment profile through ongoing conversations."