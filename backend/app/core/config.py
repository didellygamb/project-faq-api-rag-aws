from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Centraliza configurações que podem variar por ambiente. Os valores podem
    # vir do arquivo .env local ou de variáveis injetadas no container na AWS.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    database_url: str = "postgresql+psycopg://central_faq:troque-esta-senha@postgres:5432/central_faq"
    jwt_secret: str = "troque-por-uma-chave-longa-e-aleatoria"
    jwt_algorithm: str = "HS256"
    ollama_url: str = "http://ollama:11434"
    ollama_llm_model: str = "llama3.2:3b"
    ollama_embedding_model: str = "nomic-embed-text"
    llm_provider: str = "ollama"
    bedrock_model_id: str = "us.amazon.nova-micro-v1:0"
    uploads_dir: str = "/app/data/uploads"
    # Em desenvolvimento os PDFs ficam no volume Docker. Na AWS, a instância
    # usa a role IAM para gravar os originais no bucket privado indicado aqui.
    storage_backend: str = "local"
    s3_documents_bucket: str | None = None
    aws_region: str | None = None
    allowed_origins: str = "http://localhost:8501"
    seed_demo_users: bool = True


@lru_cache
def get_settings() -> Settings:
    # Evita recriar Settings em toda requisição; a aplicação reutiliza a mesma
    # configuração durante seu ciclo de vida.
    return Settings()
