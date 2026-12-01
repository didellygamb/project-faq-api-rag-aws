from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from app.api import auth, faqs, query
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_password
from app.models import User
from app.request_logging import RequestLoggingMiddleware

settings = get_settings()


def seed_users() -> None:
    # Cria contas apenas para demonstração. Em produção, este fluxo deve ser
    # substituído por cadastro controlado ou SSO corporativo.
    if not settings.seed_demo_users:
        return
    db: Session = SessionLocal()
    try:
        for email, name, role, area in [
            ("admin@empresa.local", "Administração", "admin", "Corporativo"),
            ("gestor@empresa.local", "Ana Lima", "manager", "Tecnologia"),
            ("colaborador@empresa.local", "João Santos", "viewer", "Comercial"),
        ]:
            if not db.query(User).filter(User.email == email).first():
                db.add(User(email=email, full_name=name, role=role, area=area, password_hash=hash_password("senha123")))
        db.commit()
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Startup: cria as tabelas e dados de demonstração antes de aceitar chamadas.
    Base.metadata.create_all(bind=engine)
    seed_users()
    yield


app = FastAPI(title="Central FAQ RAG", version="0.1.0", lifespan=lifespan)
# Em produção, ALLOWED_ORIGINS deve conter apenas o endereço interno publicado
# pelo Load Balancer. CORS não substitui VPN, WAF ou Security Groups.
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.allowed_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# Registra também chamadas recusadas pela aplicação e endpoints operacionais.
app.add_middleware(RequestLoggingMiddleware)
app.include_router(auth.router)
app.include_router(faqs.router)
app.include_router(query.router)


@app.get("/health")
def health():
    # Endpoint operacional simples para Docker e monitoramento verificarem a API.
    return {"status": "healthy", "service": "central-faq-rag"}
