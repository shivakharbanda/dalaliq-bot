"""
User preference and profile schemas for financial advisory
"""
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

class RiskTolerance(str, Enum):
    CONSERVATIVE = "conservative"
    MODERATE = "moderate" 
    AGGRESSIVE = "aggressive"
    UNKNOWN = "unknown"

class InvestmentExperience(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    UNKNOWN = "unknown"

class Language(str, Enum):
    ENGLISH = "en"
    HINDI = "hi"

class UserProfile(BaseModel):
    """User profile for personalized financial advice"""
    user_id: str
    risk_tolerance: RiskTolerance = RiskTolerance.UNKNOWN
    investment_experience: InvestmentExperience = InvestmentExperience.UNKNOWN
    preferred_language: Language = Language.ENGLISH
    interested_sectors: List[str] = Field(default_factory=list)
    watchlist: List[str] = Field(default_factory=list)
    investment_goals: List[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.now)
    updated_at: datetime = Field(default_factory=datetime.now)
    
    class Config:
        use_enum_values = True

class ConversationMetadata(BaseModel):
    """Metadata for conversation context"""
    timestamp: datetime
    query_type: str  # stock_analysis, general_advice, portfolio_question
    stocks_discussed: List[str] = Field(default_factory=list)
    recommendations_given: List[str] = Field(default_factory=list)
    user_sentiment: Optional[str] = None  # positive, negative, neutral, anxious
    
class UserContext(BaseModel):
    """Complete user context for AI conversations"""
    profile: UserProfile
    recent_conversations: List[Dict[str, Any]] = Field(default_factory=list)
    conversation_summary: Optional[str] = None
    extracted_facts: Dict[str, Any] = Field(default_factory=dict)
    last_interaction: Optional[datetime] = None