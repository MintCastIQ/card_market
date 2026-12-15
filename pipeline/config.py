import os
from dataclasses import dataclass
from urllib.parse import quote_plus

from dotenv import load_dotenv

load_dotenv(override=True)

def _build_database_url() -> str:
    if explicit_url := os.getenv("DATABASE_URL"):
        return explicit_url
    password = quote_plus(os.getenv("MARKETPLACE_DB_PASSWORD", ""))
    host = os.getenv("MARKETPLACE_DB_HOST", "")
    port = os.getenv("MARKETPLACE_DB_PORT", "")
    user = os.getenv("MARKETPLACE_DB_USER", "")
    dbname = os.getenv("MARKETPLACE_DB_NAME", "")
    return f"postgresql://{user}:{password}@{host}:{port}/{dbname}"

@dataclass(frozen=True)
class OpenWebUIConfig:
    base_url: str = os.getenv("OPENWEBUI_BASE_URL", "")
    api_key: str = os.getenv("OPENWEBUI_API_KEY", "")
    timeout: int = int(os.getenv("OPENWEBUI_TIMEOUT", ""))

    # Domain-specific Open WebUI Workspace Model IDs (must match the slug under the title)
    chunker_model: str = os.getenv("MINTCASTIQ_CHUNKER_MODEL", "")
    preprocess_model: str = os.getenv("MINTCASTIQ_PREPROCESS_MODEL", "")
    parse_model: str = os.getenv("MINTCASTIQ_PARSE_MODEL", "")
    transform_model: str = os.getenv("MINTCASTIQ_TRANSFORM_MODEL", "")
    expert_model: str = os.getenv("MINTCASTIQ_EXPERT_MODEL", "mintcastiq-checklist-expert")



    # Pipeline tuning
    chunk_max_tokens: int = int(os.getenv("MINTCASTIQ_CHUNK_MAX_TOKENS", ""))
    ai_version: str = os.getenv("MINTCASTIQ_AI_VERSION", "")
    database_url: str = _build_database_url()

CONFIG = OpenWebUIConfig()