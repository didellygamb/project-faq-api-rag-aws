from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from app.core.config import get_settings

settings = get_settings()
# Engine representa a conexão reutilizável com PostgreSQL. A URL vem do .env.
engine = create_engine(settings.database_url, pool_pre_ping=True)
# Cada requisição recebe sua própria sessão, fechada ao final pelo get_db().
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    # Todas as tabelas SQLAlchemy herdam desta classe para serem criadas juntas.
    pass


def get_db():
    # Dependência FastAPI: entrega uma sessão ao endpoint e garante fechamento.
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
