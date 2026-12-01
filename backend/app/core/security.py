from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from passlib.context import CryptContext
from app.core.config import get_settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
settings = get_settings()


def hash_password(password: str) -> str:
    # Nunca salva senha em texto puro: bcrypt gera um hash com salt.
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    # Compara a senha informada com o hash armazenado sem recuperar a senha.
    return pwd_context.verify(password, hashed)


def create_access_token(user_id: int, role: str) -> str:
    # JWT carrega apenas identificação e papel do usuário; expira em oito horas.
    payload = {"sub": str(user_id), "role": role, "exp": datetime.now(timezone.utc) + timedelta(hours=8)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    # Valida assinatura e expiração. Token inválido não segue para a rota.
    try:
        return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise ValueError("Token inválido ou expirado") from exc
