# DalalIQ Bot

A sophisticated Telegram bot designed for financial analysis and market research, providing intelligent insights through AI-powered research and sentiment analysis.

## 🚀 Features

- **📈 Company Overview Analysis**: Get comprehensive company analysis using advanced AI research capabilities
- **📰 News Sentiment Analysis**: Real-time sentiment analysis of financial news for specific stocks or the broader Indian stock market  
- **💰 Earnings Analysis**: Track and analyze earnings data (feature in development)
- **🧠 AI-Powered Fund Manager**: Personalized investment insights with memory and user profiling
- **⚡ Rate Limiting**: Built-in rate limiting and quota management for fair usage
- **💾 Redis Caching**: Efficient caching for improved performance and reduced API calls
- **🔗 Follow-up Conversations**: Interactive Q&A sessions for deeper analysis

## 🏗️ Architecture

The bot is built using:
- **Python 3.11+** with modern async/await patterns
- **python-telegram-bot** for Telegram API integration
- **GPT Researcher** for comprehensive financial research
- **Google Gemini** as the primary LLM provider
- **Redis** for caching and rate limiting
- **Docker Compose** for easy deployment
- **Poetry** for dependency management

## 📋 Prerequisites

- Python 3.11 or higher
- Redis server (can be run via Docker)
- API keys for various services (see Configuration section)

## 🛠️ Installation

### 1. Clone the Repository
```bash
git clone https://github.com/yourusername/dalaliq-bot.git
cd dalaliq-bot
```

### 2. Install Dependencies
```bash
# Using Poetry (recommended)
poetry install

# Or using pip
pip install -r requirements.txt
```

### 3. Configure Environment Variables
```bash
# Copy the example environment file
cp .env.example .env

# Edit .env with your actual configuration values
nano .env
```

### 4. Start Redis (using Docker)
```bash
docker-compose up redis -d
```

### 5. Run the Bot
```bash
# Using Poetry
poetry run python -m src.bot_setup.main

# Or directly
python -m src.bot_setup.main
```

## ⚙️ Configuration

### Required API Keys

1. **Telegram Bot Token**
   - Create a bot via [@BotFather](https://t.me/BotFather)
   - Set `BOT_TOKEN` in your `.env` file

2. **Google Gemini API**
   - Get API key from [Google AI Studio](https://makersuite.google.com/)
   - Set `GEMINI_API_KEY` and `GOOGLE_API_KEY`

3. **Research APIs**
   - **Tavily API**: Get key from [Tavily](https://tavily.com/)
   - **Exa API**: Get key from [Exa](https://exa.ai/)

4. **Sentiment Analysis API**
   - Set `SENTIMENT_API_BASE` to your sentiment analysis endpoint

5. **Redis Configuration**
   - Set `REDIS_PASSWORD` and `REDIS_URL`

### Environment Variables

| Variable | Required | Description | Default |
|----------|----------|-------------|---------|
| `BOT_TOKEN` | ✅ | Telegram bot token | - |
| `REDIS_URL` | ✅ | Redis connection URL | - |
| `REDIS_PASSWORD` | ✅ | Redis password | - |
| `GEMINI_API_KEY` | ✅ | Google Gemini API key | - |
| `GOOGLE_API_KEY` | ✅ | Google API key | - |
| `TAVILY_API_KEY` | ✅ | Tavily API key for web search | - |
| `EXA_API_KEY` | ✅ | Exa API key for research | - |
| `SENTIMENT_API_BASE` | ✅ | Sentiment analysis API endpoint | - |
| `FREE_DAILY_QUOTA_PER_COMMAND` | ❌ | Daily quota per command | 1000 |
| `RATE_BURST` | ❌ | Rate limiting burst size | 3 |
| `RATE_PER_MIN` | ❌ | Rate per minute | 1.0 |
| `KEY_PREFIX` | ❌ | Redis key prefix | tgsvc |
| `FAST_LLM` | ❌ | Fast LLM model | google_genai:gemini-1.5-flash |
| `SMART_LLM` | ❌ | Smart LLM model | google_genai:gemini-1.5-pro |
| `STRATEGIC_LLM` | ❌ | Strategic LLM model | google_genai:gemini-1.5-pro |
| `EMBEDDING` | ❌ | Embedding model | google_genai:models/text-embedding-004 |

## 🤖 Bot Commands

### Core Commands

- `/start` - Start the bot and get welcome message
- `/help` - Show help information and available commands

### Analysis Commands

- `/overview <company name> [SYMBOL]` - Get comprehensive company analysis
  - Example: `/overview Apple AAPL`
  - Example: `/overview Reliance Industries`

- `/sentiment [STOCK]` - Get news sentiment analysis
  - Example: `/sentiment AAPL`
  - Example: `/sentiment` (defaults to Indian stock market)

- `/earnings` - Earnings analysis (coming soon)

### Interactive Features

- **Follow-up Questions**: After running `/overview`, you can ask follow-up questions about the company
- **Inline Keyboards**: Use buttons to navigate between full reports, summaries, and sources
- **Cached Results**: Recent analyses are cached for quick access

## 🏗️ Project Structure

```
dalaliq-bot/
├── src/
│   ├── bot_setup/           # Telegram bot configuration and handlers
│   │   ├── main.py         # Bot entry point and command setup
│   │   ├── overview.py     # Company overview analysis handler
│   │   ├── sentiment.py    # News sentiment analysis handler
│   │   ├── earnings.py     # Earnings analysis handler
│   │   ├── setup_cmds.py   # Basic bot commands (start, help)
│   │   └── bot_utils.py    # Utility functions for bot operations
│   ├── utils/              # Core utilities
│   │   ├── constants.py    # Environment variable management
│   │   ├── free_enforcer.py # Rate limiting and quota enforcement
│   │   └── llm.py         # LLM utility functions
│   ├── researcher/         # AI research capabilities
│   │   ├── researcher.py   # GPT Researcher integration
│   │   ├── overview.py     # Company research logic
│   │   └── research_config.json # Research configuration
│   ├── fund_manager/       # AI fund manager functionality
│   │   ├── fund_manager.py # Main fund manager AI
│   │   ├── smart_profiler.py # User profiling
│   │   └── prompts.py     # AI prompts and templates
│   └── memory/             # User memory and context management
│       ├── memory_manager.py # Memory management
│       ├── user_schemas.py   # User data schemas
│       ├── zep_client.py     # Zep memory client
│       └── fallback_memory.py # Fallback memory implementation
├── user_memory/            # User data storage
├── docker-compose.yaml     # Docker composition for Redis
├── pyproject.toml         # Poetry configuration
├── .env.example          # Environment variables template
└── README.md            # This file
```

## 🐳 Docker Deployment

### Using Docker Compose

1. **Configure Environment**
   ```bash
   cp .env.example .env
   # Edit .env with your configuration
   ```

2. **Start Services**
   ```bash
   docker-compose up -d
   ```

### Manual Docker Setup

```bash
# Start Redis
docker run -d \
  --name redis \
  -p 6379:6379 \
  -e REDIS_PASSWORD=your_password \
  redis:7-alpine \
  redis-server --requirepass your_password

# Run the bot (after building your image)
docker run -d \
  --name dalaliq-bot \
  --env-file .env \
  --link redis:redis \
  your-bot-image
```

## 🔧 Development

### Setting Up Development Environment

1. **Install Poetry**
   ```bash
   curl -sSL https://install.python-poetry.org | python3 -
   ```

2. **Install Dependencies**
   ```bash
   poetry install
   ```

3. **Activate Virtual Environment**
   ```bash
   poetry shell
   ```

4. **Run in Development Mode**
   ```bash
   poetry run python -m src.bot_setup.main
   ```

### Code Structure Guidelines

- **Async/Await**: All bot handlers and external API calls use async/await
- **Error Handling**: Comprehensive error handling with logging
- **Rate Limiting**: Built-in rate limiting for API protection
- **Caching**: Redis-based caching for performance
- **Type Hints**: Full type annotations throughout the codebase

## 📊 Usage Examples

### Company Analysis
```
/overview Tesla TSLA
```
This will:
1. Research Tesla using multiple data sources
2. Generate an AI-powered analysis
3. Provide options to view full report, sources, or ask follow-up questions

### Sentiment Analysis
```
/sentiment AAPL
```
This will:
1. Fetch recent news about Apple
2. Analyze sentiment using AI
3. Provide headlines, summaries, and sentiment scores

### Follow-up Questions
After running `/overview`, you can ask:
- "Should I buy this stock now?"
- "What are the main risks?"
- "Compare with competitors"

## 🚨 Error Handling

The bot includes comprehensive error handling for:
- **API Rate Limits**: Automatic retry with exponential backoff
- **Network Issues**: Timeout handling and connection retries  
- **Invalid Input**: User-friendly error messages
- **Service Downtime**: Graceful degradation and fallbacks

## 🔒 Security Features

- **API Key Protection**: Environment variables for sensitive data
- **Rate Limiting**: Per-user quotas and rate limiting
- **Input Validation**: Sanitization of user inputs
- **Error Logging**: Secure logging without exposing sensitive data

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🆘 Troubleshooting

### Common Issues

1. **Bot Not Responding**
   - Check if the bot token is correct
   - Verify the bot is started with `/start`
   - Check logs for error messages

2. **Redis Connection Issues**
   - Ensure Redis is running (`docker-compose up redis -d`)
   - Verify Redis URL and password in `.env`

3. **API Errors**
   - Check all API keys are valid and have sufficient credits
   - Verify API endpoints are accessible

4. **Rate Limiting**
   - Default quotas are conservative; adjust in `.env` if needed
   - Check Redis for rate limit keys if issues persist

### Debug Mode

Set logging level to DEBUG in the code:
```python
logging.basicConfig(level=logging.DEBUG, format="%(asctime)s %(levelname)s %(message)s")
```

## 📞 Support

For support and questions:
- Open an issue on GitHub
- Check the troubleshooting section above
- Review logs for detailed error information

## 🗺️ Roadmap

- [ ] Enhanced earnings analysis
- [ ] Portfolio tracking capabilities  
- [ ] Advanced charting and visualization
- [ ] Multi-language support
- [ ] Mobile app integration
- [ ] Real-time alerts and notifications