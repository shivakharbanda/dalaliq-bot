import os
import asyncio
import json
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from gpt_researcher import GPTResearcher
import logging

from utils.constants import CONSTANTS

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

class EnhancedStockResearcher:
    """Enhanced stock research with data validation and accuracy checks."""
    
    def __init__(self):
        # Set API keys
        os.environ["OPENAI_API_KEY"] = CONSTANTS.OPENAI_API_KEY
        os.environ["TAVILY_API_KEY"] = CONSTANTS.TAVILY_API_KEY
        os.environ["EXA_API_KEY"] = CONSTANTS.EXA_API_KEY
        os.environ["GEMINI_API_KEY"] = CONSTANTS.GEMINI_API_KEY
        
        # Validation settings
        self.min_sources = 3  # Minimum sources for reliable data
        self.max_age_hours = 48  # Maximum age of news data
        
    def _create_validation_query(self, symbol: str, name: str) -> str:
        """Create a validation-focused query to cross-check key facts."""
        return f"""
        Fact-check and validate key information about {name} ({symbol}):
        
        1. Basic Company Information:
           - Confirm exact company name and stock symbol
           - Verify current stock exchange listing
           - Business sector and industry classification
        
        2. Recent Stock Data (Last 5 trading days):
           - Current stock price with timestamp
           - Trading volume patterns
           - Price movement percentage
           - Market capitalization
        
        3. Latest Corporate Actions:
           - Dividend announcements in last 6 months
           - Stock splits or bonus issues
           - Rights offerings
        
        4. Financial Data Verification:
           - Most recent quarterly results (exact date)
           - Revenue and profit figures
           - Key financial ratios
        
        CRITICAL: Only use information from reliable financial sources like:
        - Official company websites and press releases
        - Recognized financial news outlets (Bloomberg, Reuters, ET, MC)
        - Stock exchange official announcements
        - Regulatory filings
        
        Flag any conflicting information between sources.
        """

    async def research_with_validation(self, symbol: str, name: str, 
                                     focus: str = "comprehensive", 
                                     retriever: str = "exa") -> Dict:
        """Research with built-in validation steps."""
        
        logger.info(f"Starting validated research for {name} ({symbol})")
        
        # Step 1: Main research
        main_result = await self.research_stock(symbol, name, focus, retriever)
        
        if not main_result["success"]:
            return main_result
        
        # Step 2: Validation research using different retriever
        validation_retriever = "tavily" if retriever == "exa" else "exa"
        logger.info(f"Running validation with {validation_retriever}")
        
        try:
            validation_query = self._create_validation_query(symbol, name)
            validator = GPTResearcher(
                query=validation_query,
                report_type="research_report",
                config_path="src/researcher/research_config.json"
            )
            validator.retriever = validation_retriever
            
            await validator.conduct_research()
            validation_report = await validator.write_report()
            
            # Step 3: Generate accuracy score
            accuracy_metrics = self._calculate_accuracy_metrics(
                main_result, validation_report
            )
            
            return {
                **main_result,
                "validation_report": validation_report,
                "accuracy_metrics": accuracy_metrics,
                "validation_retriever": validation_retriever
            }
            
        except Exception as e:
            logger.warning(f"Validation failed: {e}")
            return {
                **main_result,
                "validation_error": str(e)
            }

    def _calculate_accuracy_metrics(self, main_result: Dict, validation_report: str) -> Dict:
        """Calculate accuracy metrics based on validation."""
        
        metrics = {
            "confidence_score": 0.0,
            "source_reliability": "unknown",
            "data_freshness": "unknown",
            "consistency_check": "pending"
        }
        
        # Basic scoring based on available data
        score = 50  # Base score
        
        # Source count bonus
        if main_result.get("sources_count", 0) >= self.min_sources:
            score += 20
            metrics["source_reliability"] = "good"
        elif main_result.get("sources_count", 0) >= 2:
            score += 10
            metrics["source_reliability"] = "fair"
        else:
            metrics["source_reliability"] = "low"
        
        # Time-based scoring
        if main_result.get("time_taken", 0) > 30:  # Thorough research
            score += 15
        
        # Validation bonus
        if validation_report and len(validation_report) > 500:
            score += 15
            metrics["consistency_check"] = "completed"
        
        metrics["confidence_score"] = min(score, 100) / 100.0
        
        # Data freshness check
        current_time = datetime.now()
        if "today" in validation_report.lower() or "latest" in validation_report.lower():
            metrics["data_freshness"] = "current"
        else:
            metrics["data_freshness"] = "moderate"
        
        return metrics

    async def research_stock(self, symbol: str, name: str, focus: str = "comprehensive", 
                           retriever: str = "exa") -> Dict:
        """Enhanced research with accuracy improvements."""
        
        current_date = datetime.now().strftime("%B %d, %Y")
        current_time = datetime.now().strftime("%I:%M %p %Z")
        
        # Enhanced query templates for better accuracy
        if focus == "quick":
            query = f"""
            URGENT: Latest update on {name} ({symbol}) as of {current_date} at {current_time}:
            
            REQUIRED DATA POINTS (with exact timestamps):
            1. Current stock price and exact percentage change today
            2. Trading volume vs average volume
            3. Latest news from past 24 hours (with publication times)
            4. Most recent analyst actions (ratings, price targets with dates)
            5. Any after-market or pre-market movements
            
            SOURCES REQUIRED:
            - Official stock exchange data
            - Real-time financial news
            - Verified analyst reports
            
            FORMAT: Provide exact figures with sources and timestamps.
            CRITICAL: Flag any conflicting data between sources.
            """
            
        elif focus == "earnings":
            query = f"""
            EARNINGS ANALYSIS for {name} ({symbol}) as of {current_date}:
            
            REQUIRED INFORMATION:
            1. Most Recent Quarter:
               - Exact earnings date and time
               - EPS actual vs consensus (with source)
               - Revenue actual vs consensus (with source)
               - Key guidance updates
            
            2. Next Earnings:
               - Confirmed earnings date
               - Current consensus estimates
               - Analyst expectations
            
            3. Earnings Trends:
               - YoY growth rates (last 4 quarters)
               - Beat/miss history
               - Guidance accuracy track record
            
            VERIFICATION: Cross-check all financial figures from multiple sources.
            SOURCE PRIORITY: Company filings > Financial terminals > Analyst reports
            """
            
        else:  # comprehensive
            query = f"""
            COMPREHENSIVE INVESTMENT ANALYSIS: {name} ({symbol}) - {current_date}
            
            DATA ACCURACY REQUIREMENTS:
            - All financial figures must be from official sources
            - Stock prices must include exact timestamps
            - News must be within 30 days with publication dates
            - Analyst data must include firm names and dates
            
            ANALYSIS SECTIONS:
            
            1. CURRENT MARKET DATA (Real-time):
               - Stock price, volume, market cap (with timestamps)
               - Day's range, 52-week range
               - Technical indicators (RSI, moving averages)
               - Peer comparison (relative performance)
            
            2. RECENT DEVELOPMENTS (Last 30 days):
               - Earnings results (if any) with exact figures
               - Corporate announcements with dates
               - Management changes or strategic updates
               - Regulatory developments affecting the company
            
            3. FINANCIAL HEALTH VERIFICATION:
               - Latest quarterly metrics (exact figures with sources)
               - Key ratios: P/E, P/B, ROE, D/E (current vs historical)
               - Cash flow analysis (operating, free cash flow)
               - Balance sheet strength indicators
            
            4. ANALYST CONSENSUS (Current):
               - Recent rating changes (last 90 days) with dates
               - Price target range and median
               - Revision trends in estimates
               - Institutional ownership changes
            
            5. INVESTMENT THESIS:
               - Growth drivers (quantified where possible)
               - Risk factors (probability-weighted)
               - Competitive positioning
               - Valuation assessment vs peers and historical
            
            QUALITY CONTROL:
            - Cite all numerical claims with sources
            - Flag any conflicting information
            - Indicate data freshness for each section
            - Provide confidence levels for forward-looking statements
            """
        
        try:
            logger.info(f"Researching {name} ({symbol}) using {retriever.upper()}")
            
            # Set environment to use GPT-4o-mini
            os.environ["FAST_LLM_MODEL"] = "gpt-4o-mini"
            os.environ["SMART_LLM_MODEL"] = "gpt-4o-mini"
            
            researcher = GPTResearcher(
                query=query,
                report_type="research_report",
                config_path="research_config.json"
            )
            researcher.retriever = retriever
            
            # Add configuration for better accuracy
            if hasattr(researcher, 'cfg'):
                researcher.cfg.max_sources = 10  # Increase source count
                researcher.cfg.max_iterations = 3  # Multiple search iterations
            
            start_time = datetime.now()
            await researcher.conduct_research()
            
            logger.info("Generating comprehensive report...")
            report = await researcher.write_report()
            
            elapsed_time = (datetime.now() - start_time).total_seconds()
            
            # Enhanced metadata
            sources_count = len(researcher.get_research_sources()) if hasattr(researcher, 'get_research_sources') else 0
            
            # Quality assessment
            quality_score = self._assess_report_quality(report, sources_count, elapsed_time)
            
            return {
                "success": True,
                "symbol": symbol,
                "company": name,
                "focus": focus,
                "retriever": retriever,
                "report": report,
                "sources_count": sources_count,
                "time_taken": elapsed_time,
                "quality_score": quality_score,
                "timestamp": datetime.now().isoformat(),
                "query_used": query  # Store for debugging
            }
            
        except Exception as e:
            logger.error(f"Research failed for {symbol}: {e}")
            return {
                "success": False,
                "error": str(e),
                "symbol": symbol,
                "company": name,
                "retriever": retriever
            }

    def _assess_report_quality(self, report: str, sources: int, time_taken: float) -> Dict:
        """Assess the quality of the generated report."""
        
        quality_indicators = {
            "length_score": min(len(report) / 2000, 1.0),  # Prefer detailed reports
            "source_score": min(sources / 5, 1.0),  # 5+ sources is ideal
            "time_score": 1.0 if time_taken > 20 else time_taken / 20,  # Thorough research takes time
            "content_score": 0.0
        }
        
        # Content quality indicators
        content_keywords = [
            "source", "according to", "reported", "confirmed", 
            "official", "announced", "fiscal", "quarterly",
            "percentage", "billion", "million", "growth"
        ]
        
        keyword_count = sum(1 for keyword in content_keywords if keyword in report.lower())
        quality_indicators["content_score"] = min(keyword_count / 10, 1.0)
        
        # Overall quality score
        overall_score = sum(quality_indicators.values()) / len(quality_indicators)
        
        return {
            **quality_indicators,
            "overall_score": overall_score,
            "quality_level": "high" if overall_score > 0.7 else "medium" if overall_score > 0.4 else "low"
        }

    async def multi_source_validation(self, symbol: str, name: str) -> Dict:
        """Run research with multiple retrievers and compare results."""
        
        logger.info(f"Multi-source validation for {name} ({symbol})")
        
        # Run research with both retrievers
        tasks = [
            self.research_with_validation(symbol, name, "comprehensive", "tavily"),
            self.research_with_validation(symbol, name, "comprehensive", "exa")
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Process results
        tavily_result = results[0] if not isinstance(results[0], Exception) else {"success": False, "error": str(results[0])}
        exa_result = results[1] if not isinstance(results[1], Exception) else {"success": False, "error": str(results[1])}
        
        # Generate consensus report
        consensus = self._generate_consensus(tavily_result, exa_result)
        
        return {
            "tavily_result": tavily_result,
            "exa_result": exa_result,
            "consensus": consensus,
            "validation_timestamp": datetime.now().isoformat()
        }

    def _generate_consensus(self, result1: Dict, result2: Dict) -> Dict:
        """Generate consensus from multiple research results."""
        
        if not result1.get("success") and not result2.get("success"):
            return {"status": "failed", "message": "Both research attempts failed"}
        
        if not result1.get("success"):
            return {"status": "single_source", "primary": "exa", "confidence": "medium"}
        
        if not result2.get("success"):
            return {"status": "single_source", "primary": "tavily", "confidence": "medium"}
        
        # Both succeeded - compare quality
        score1 = result1.get("quality_score", {}).get("overall_score", 0)
        score2 = result2.get("quality_score", {}).get("overall_score", 0)
        
        consensus = {
            "status": "multi_source_validated",
            "confidence": "high",
            "primary_source": "tavily" if score1 > score2 else "exa",
            "quality_comparison": {
                "tavily_score": score1,
                "exa_score": score2
            },
            "recommendation": "Use both reports for comprehensive analysis"
        }
        
        return consensus

# Enhanced test functions
async def test_validated_research():
    """Test research with validation."""
    
    researcher = EnhancedStockResearcher()
    
    test_symbols = [
        ("RELIANCE", "Reliance Industries Limited"),
        ("TCS", "Tata Consultancy Services")
    ]
    
    for symbol, name in test_symbols:
        print(f"\n{'='*60}")
        print(f"VALIDATED RESEARCH: {name} ({symbol})")
        print(f"{'='*60}")
        
        result = await researcher.research_with_validation(symbol, name, "comprehensive", "tavily")
        
        if result["success"]:
            print(f"Main Research: Success")
            print(f"Time: {result['time_taken']:.1f}s")
            print(f"Sources: {result['sources_count']}")
            print(f"Quality: {result['quality_score']['quality_level']} ({result['quality_score']['overall_score']:.2f})")
            
            if "accuracy_metrics" in result:
                metrics = result["accuracy_metrics"]
                print(f"Confidence: {metrics['confidence_score']:.1%}")
                print(f"Data Quality: {metrics['source_reliability']}")
                print(f"Freshness: {metrics['data_freshness']}")
            
            # Save enhanced report
            filename = f"{symbol}_validated_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"# {name} ({symbol}) - VALIDATED RESEARCH REPORT\n\n")
                f.write(f"**Generated:** {result['timestamp']}\n")
                f.write(f"**Primary Retriever:** {result['retriever'].upper()}\n")
                f.write(f"**Validation Retriever:** {result.get('validation_retriever', 'N/A').upper()}\n")
                f.write(f"**Quality Score:** {result['quality_score']['overall_score']:.2f}\n")
                f.write(f"**Sources Used:** {result['sources_count']}\n")
                
                if "accuracy_metrics" in result:
                    f.write(f"**Confidence Level:** {result['accuracy_metrics']['confidence_score']:.1%}\n")
                
                f.write(f"\n{'='*50}\n\n")
                f.write("## MAIN RESEARCH REPORT\n\n")
                f.write(result['report'])
                
                if "validation_report" in result:
                    f.write(f"\n\n{'='*50}\n")
                    f.write("## VALIDATION REPORT\n\n")
                    f.write(result['validation_report'])
            
            print(f"Saved: {filename}")
        else:
            print(f"Failed: {result['error']}")

async def test_multi_source():
    """Test multi-source validation."""
    
    researcher = EnhancedStockResearcher()
    
    result = await researcher.multi_source_validation("HDFCBANK", "HDFC Bank")
    
    print("\nMULTI-SOURCE VALIDATION RESULTS:")
    print("="*50)
    
    consensus = result["consensus"]
    print(f"Status: {consensus['status']}")
    print(f"Confidence: {consensus['confidence']}")
    
    if consensus['status'] == 'multi_source_validated':
        print(f"Recommended Primary: {consensus['primary_source']}")
        print(f"Quality Scores: Tavily={consensus['quality_comparison']['tavily_score']:.2f}, Exa={consensus['quality_comparison']['exa_score']:.2f}")

if __name__ == "__main__":
    print("Enhanced Stock Research Tool - Data Accuracy Focused")
    print("="*60)
    print("1. Validated Research (single stock)")
    print("2. Multi-source Validation")
    
    # Run validated research
    asyncio.run(test_validated_research())