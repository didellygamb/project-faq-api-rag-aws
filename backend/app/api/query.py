from fastapi import APIRouter, Depends
from app.deps import current_user
from app.models import User
from app.schemas import QueryRequest, SourceResponse
from app.services.rag import generate_answer, search
from app.core.config import get_settings

router = APIRouter(prefix="/query", tags=["Consulta"])


def format_sources(results: list[dict]) -> list[SourceResponse]:
    # Traduz o retorno técnico do Chroma em fontes legíveis para o Streamlit.
    return [
        SourceResponse(
            faq_id=item["metadata"]["faq_id"], title=item["metadata"]["title"], area=item["metadata"]["area"],
            version=item["metadata"]["version"], snippet=item["document"][:500], score=item["score"],
        )
        for item in results
    ]


@router.post("/similar")
def similar(payload: QueryRequest, _: User = Depends(current_user)):
    # Não chama o LLM gerador. Usa embeddings + ChromaDB para economizar inferência.
    return {"documents": [source.model_dump() for source in format_sources(search(payload.query, payload.top_k, payload.area, payload.category))], "model_used": None}


@router.post("")
def rag(payload: QueryRequest, _: User = Depends(current_user)):
    # Fluxo RAG: recupera chunks relevantes e só então chama o LLM local para redigir resposta.
    results = search(payload.query, payload.top_k, payload.area, payload.category)
    return {
        "answer": generate_answer(payload.query, [item["document"] for item in results]),
        "sources": [source.model_dump() for source in format_sources(results)],
        "model_used": (get_settings().bedrock_model_id if get_settings().llm_provider == "bedrock" else get_settings().ollama_llm_model) if results else None,
    }
