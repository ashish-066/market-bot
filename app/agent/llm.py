import os

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.rate_limiters import InMemoryRateLimiter


load_dotenv()


rate_limiter = InMemoryRateLimiter(
    requests_per_second=9 / 60,
    max_bucket_size=1
)


def create_model():

    api_key = os.getenv("LLM_API_KEY")
    base_url = os.getenv("LLM_BASE_URL")
    model_name = os.getenv("LLM_MODEL")

    if not all([api_key, base_url, model_name]):
        raise ValueError("Missing LLM configuration.")

    return ChatOpenAI(
        model=model_name,
        api_key=api_key,
        base_url=base_url,
        temperature=0,
        timeout=60,
        max_retries=0,
        rate_limiter=rate_limiter,
        use_responses_api=False
    )
