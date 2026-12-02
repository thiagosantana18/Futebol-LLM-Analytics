"""Configurações da aplicação carregadas de variáveis de ambiente."""
from functools import lru_cache
import os
from dotenv import load_dotenv

load_dotenv()


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "Futebol Analytics com LLM")
    MODEL_ID: str = os.getenv("MODEL_ID", "Qwen/Qwen2.5-0.5B-Instruct")
    LLM_DEVICE: str = os.getenv("LLM_DEVICE", "-1")  # -1 = CPU; 0 = primeira GPU CUDA
    LLM_MAX_NEW_TOKENS: int = int(os.getenv("LLM_MAX_NEW_TOKENS", "220"))
    LLM_TEMPERATURE: float = float(os.getenv("LLM_TEMPERATURE", "0.35"))
    HF_LOCAL_FILES_ONLY: bool = os.getenv("HF_LOCAL_FILES_ONLY", "false").lower() == "true"
    STATS_CACHE_SIZE: int = int(os.getenv("STATS_CACHE_SIZE", "16"))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
