from gpt_researcher import GPTResearcher
from gpt_researcher.utils.llm import create_chat_completion


researcher = GPTResearcher(
            query="generic query", 
            report_type="research_report",
            config_path="src/researcher/research_config.json"
        )


async def get_llm_resp(messages, temp = 0.25):
    config = researcher.cfg
    response = await create_chat_completion(
            model=config.smart_llm_model,
            messages=messages,
            temperature=temp,
            llm_provider=config.smart_llm_provider,
            max_tokens=config.smart_token_limit,
            llm_kwargs=config.llm_kwargs,
        )
    return response

