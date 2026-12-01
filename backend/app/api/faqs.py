from datetime import datetime
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pypdf import PdfReader
from io import BytesIO
from sqlalchemy.orm import Session
from app.core.config import get_settings
from app.core.database import get_db
from app.deps import current_user, manager_user
from app.models import FAQ, FAQVersion, User
from app.schemas import FAQResponse, FAQTextCreate
from app.services.rag import index_version, remove_chunks
from app.services.storage import store_pdf

router = APIRouter(prefix="/faqs", tags=["FAQs"])
settings = get_settings()


def as_response(faq: FAQ) -> FAQResponse:
    # Converte objetos SQLAlchemy em um formato estável para o cliente HTTP.
    active = next((v for v in faq.versions if v.id == faq.active_version_id), None)
    return FAQResponse(
        id=faq.id, title=faq.title, area=faq.area, category=faq.category, tags=faq.tags or [], status=faq.status,
        version=active.version_number if active else 0, owner_name=faq.owner.full_name, updated_at=faq.updated_at,
    )


def ensure_owner(faq: FAQ, user: User) -> None:
    # Manager só administra o que enviou; admin pode administrar qualquer FAQ.
    if user.role != "admin" and faq.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Você só pode gerir documentos enviados por você")


def publish(db: Session, owner: User, title: str, area: str, category: str, tags: list[str], content: str, source_filename: str | None = None, storage_key: str | None = None, faq: FAQ | None = None) -> FAQ:
    # Serviço central de publicação. É chamado tanto para FAQ novo quanto para
    # nova versão e sincroniza PostgreSQL (registro) com ChromaDB (índice RAG).
    if faq is None:
        # Primeiro envio: cria o FAQ lógico e sua versão 1.
        faq = FAQ(title=title, area=area, category=category, tags=tags, owner_id=owner.id, status="published")
        db.add(faq)
        db.flush()
        version_number = 1
    else:
        # Nova versão: remove do Chroma os chunks ativos antigos antes de indexar o novo texto.
        ensure_owner(faq, owner)
        active = db.get(FAQVersion, faq.active_version_id) if faq.active_version_id else None
        if active:
            remove_chunks(active.chunk_ids or [])
        faq.title, faq.area, faq.category, faq.tags, faq.status = title, area, category, tags, "published"
        version_number = max((version.version_number for version in faq.versions), default=0) + 1
    version = FAQVersion(
        faq_id=faq.id, version_number=version_number, content=content,
        source_filename=source_filename, storage_key=storage_key,
    )
    db.add(version)
    db.flush()
    # Salva IDs do Chroma para que arquivamento e atualização possam limpar o índice.
    version.chunk_ids = index_version(faq.id, version.id, faq.title, faq.area, faq.category, version_number, content)
    faq.active_version_id = version.id
    db.commit()
    db.refresh(faq)
    return faq


@router.post("", response_model=FAQResponse, status_code=status.HTTP_201_CREATED)
def create_text(payload: FAQTextCreate, db: Session = Depends(get_db), user: User = Depends(manager_user)):
    # Rota de publicação de texto. manager_user bloqueia viewers antes da regra de negócio.
    faq = publish(db, user, payload.title, payload.area, payload.category, payload.tags, payload.content)
    return as_response(faq)


@router.post("/upload-pdf", response_model=FAQResponse, status_code=status.HTTP_201_CREATED)
async def upload_pdf(
    file: UploadFile = File(...), title: str = Form(...), area: str = Form(...), category: str = Form("Geral"), tags: str = Form(""),
    db: Session = Depends(get_db), user: User = Depends(manager_user),
):
    # Rota multipart: recebe arquivo e metadados em uma única requisição HTTP.
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Apenas arquivos PDF são aceitos")
    data = await file.read()
    if not data or len(data) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="PDF vazio ou maior que 10 MB")
    try:
        # pypdf extrai texto. PDFs compostos apenas por imagem precisariam de OCR em evolução futura.
        text = "\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(data)).pages).strip()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Não foi possível ler o PDF") from exc
    if len(text) < 20:
        raise HTTPException(status_code=400, detail="O PDF não possui texto extraível suficiente")
    safe_name = Path(file.filename or "faq.pdf").name
    storage_key = f"originals/{datetime.utcnow():%Y/%m}/{user.id}_{datetime.utcnow().timestamp()}_{safe_name}"
    # Localmente grava no volume; na AWS, storage.py grava no bucket S3 privado
    # com a role IAM da EC2, sem chave AWS dentro da aplicação.
    store_pdf(data, storage_key)
    # O original é preservado para auditoria e futura reindexação.
    faq = publish(db, user, title, area, category, [tag.strip().lower() for tag in tags.split(",") if tag.strip()], text, safe_name, storage_key)
    return as_response(faq)


@router.get("", response_model=list[FAQResponse])
def list_faqs(area: str | None = None, mine: bool = False, db: Session = Depends(get_db), user: User = Depends(current_user)):
    # Todos autenticados leem publicados; ?mine=true restringe a lista ao gestor logado.
    query = db.query(FAQ).filter(FAQ.status == "published")
    if area:
        query = query.filter(FAQ.area == area)
    if mine:
        if user.role not in {"manager", "admin"}:
            raise HTTPException(status_code=403, detail="Apenas gestores possuem documentos próprios")
        query = query.filter(FAQ.owner_id == user.id)
    return [as_response(faq) for faq in query.order_by(FAQ.updated_at.desc()).all()]


@router.post("/{faq_id}/versions", response_model=FAQResponse)
def create_version(faq_id: int, payload: FAQTextCreate, db: Session = Depends(get_db), user: User = Depends(manager_user)):
    # Atualização não sobrescreve conteúdo: cria uma nova versão e muda active_version_id.
    faq = db.get(FAQ, faq_id)
    if not faq or faq.status == "archived":
        raise HTTPException(status_code=404, detail="FAQ não encontrado")
    return as_response(publish(db, user, payload.title, payload.area, payload.category, payload.tags, payload.content, faq=faq))


@router.delete("/{faq_id}", status_code=status.HTTP_204_NO_CONTENT)
def archive_faq(faq_id: int, db: Session = Depends(get_db), user: User = Depends(manager_user)):
    # Exclusão lógica: preserva histórico no PostgreSQL, mas tira chunks da busca vetorial.
    faq = db.get(FAQ, faq_id)
    if not faq or faq.status == "archived":
        raise HTTPException(status_code=404, detail="FAQ não encontrado")
    ensure_owner(faq, user)
    for version in faq.versions:
        remove_chunks(version.chunk_ids or [])
    faq.status = "archived"
    db.commit()
