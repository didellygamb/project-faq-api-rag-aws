from datetime import datetime
from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    # Corpo JSON aceito pelo endpoint de login.
    email: str
    password: str


class FAQTextCreate(BaseModel):
    # Contrato do FAQ enviado diretamente em texto pela tela do gestor.
    title: str = Field(min_length=3, max_length=255)
    area: str = Field(min_length=2, max_length=100)
    category: str = Field(default="Geral", max_length=100)
    tags: list[str] = Field(default_factory=list)
    content: str = Field(min_length=20, max_length=50000)


class FAQResponse(BaseModel):
    # Formato seguro devolvido ao frontend; não expõe hash de senha ou conteúdo interno.
    id: int
    title: str
    area: str
    category: str
    tags: list[str]
    status: str
    version: int
    owner_name: str
    updated_at: datetime


class QueryRequest(BaseModel):
    # Parâmetros compartilhados entre RAG e busca semântica.
    query: str = Field(min_length=3, max_length=1000)
    top_k: int = Field(default=3, ge=1, le=10)
    area: str | None = None
    category: str | None = None


class SourceResponse(BaseModel):
    # Uma fonte recuperada do ChromaDB e exibida para dar rastreabilidade à resposta.
    faq_id: int
    title: str
    area: str
    version: int
    snippet: str
    score: float
