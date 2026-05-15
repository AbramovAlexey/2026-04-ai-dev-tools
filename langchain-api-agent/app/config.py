from dotenv import load_dotenv
import os

load_dotenv()


class Settings:
    groq_api_key: str = os.getenv("GROQ_API_KEY", "")
    llm_model: str = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
    api_base_url: str = os.getenv("API_BASE_URL", "http://localhost:8000")


def get_settings() -> Settings:
    return Settings()
