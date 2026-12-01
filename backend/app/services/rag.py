import uuid
import boto3
import chromadb
import httpx
from app.core.config import get_settings

settings = get_settings()
_collection = None


def get_collection():
    """Conecta ao Chroma somente quando uma operação RAG for solicitada."""
    global _collection
    if _collection is None:
        # Conexão tardia: API pode subir mesmo se ChromaDB estiver iniciando no Docker.
        chroma = chromadb.HttpClient(host="chroma", port=8000)
        _collection = chroma.get_or_create_collection(
            "central_faq", metadata={"hnsw:space": "cosine"}
        )
    return _collection


def embed(texts: list[str]) -> list[list[float]]:
    # Chamada interna HTTP ao Ollama. Não envia dados para Groq/OpenAI externos.
    response = httpx.post(
        f"{settings.ollama_url}/api/embed",
        json={"model": settings.ollama_embedding_model, "input": texts},
        timeout=120,
    )
    response.raise_for_status()
    return response.json()["embeddings"]


def chunk_text(text: str, size: int = 1200, overlap: int = 150) -> list[str]:
    # ChromaDB indexa chunks, não o PDF inteiro. Overlap reduz perda de contexto nas bordas.
    text = " ".join(text.split())
    if len(text) <= size:
        return [text]
    chunks, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            boundary = text.rfind(". ", start, end)
            end = boundary + 1 if boundary > start + 300 else end
        chunks.append(text[start:end].strip())
        start = max(end - overlap, start + 1)
    return chunks


def index_version(faq_id: int, version_id: int, title: str, area: str, category: str, version: int, content: str) -> list[str]:
    # Indexação: texto -> chunks -> embeddings -> ChromaDB. Retorna IDs dos chunks criados.
    chunks = chunk_text(content)
    ids = [f"faq-{faq_id}-version-{version_id}-chunk-{uuid.uuid4().hex[:10]}" for _ in chunks]
    get_collection().add(
        ids=ids,
        documents=chunks,
        embeddings=embed(chunks),
        metadatas=[{"faq_id": faq_id, "version_id": version_id, "title": title, "area": area, "category": category, "version": version} for _ in chunks],
    )
    return ids


def remove_chunks(chunk_ids: list[str]) -> None:
    # Chamado ao arquivar ou substituir versão para evitar respostas com conteúdo antigo.
    if chunk_ids:
        get_collection().delete(ids=chunk_ids)


def search(query: str, top_k: int, area: str | None = None, category: str | None = None) -> list[dict]:
    # Busca semântica: vetor da pergunta comparado aos vetores persistidos no ChromaDB.
    params = {"query_embeddings": embed([query]), "n_results": top_k, "include": ["documents", "metadatas", "distances"]}
    filters = []
    if area:
        filters.append({"area": area})
    if category:
        filters.append({"category": category})
    if len(filters) == 1:
        params["where"] = filters[0]
    elif filters:
        params["where"] = {"$and": filters}
    result = get_collection().query(**params)
    return [
        {"document": result["documents"][0][i], "metadata": result["metadatas"][0][i], "score": round(max(0, 1 - result["distances"][0][i]), 4)}
        for i in range(len(result["ids"][0]))
    ]


def generate_answer(question: str, contexts: list[str]) -> str:
    # Etapa gerativa do RAG. O prompt limita o modelo aos contextos recuperados.
    if not contexts:
        return "Não encontrei um FAQ publicado com informação suficiente para responder."
    prompt = """Responda em português usando somente os FAQs abaixo. Se a informação não estiver nas fontes, diga isso claramente.\n\nFAQs:\n""" + "\n\n---\n\n".join(contexts) + f"\n\nPergunta: {question}\nResposta:"
    if settings.llm_provider == "bedrock":
        client = boto3.client("bedrock-runtime", region_name=settings.aws_region)
        result = client.converse(
            modelId=settings.bedrock_model_id,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"maxTokens": 512, "temperature": 0.2},
        )
        return "\n".join(part["text"] for part in result["output"]["message"]["content"] if "text" in part).strip()
    if settings.llm_provider != "ollama":
        raise ValueError("LLM_PROVIDER deve ser ollama ou bedrock")
    response = httpx.post(
        f"{settings.ollama_url}/api/generate",
        json={"model": settings.ollama_llm_model, "prompt": prompt, "stream": False, "options": {"temperature": 0.2}},
        timeout=180,
    )
    response.raise_for_status()
    return response.json()["response"].strip()
