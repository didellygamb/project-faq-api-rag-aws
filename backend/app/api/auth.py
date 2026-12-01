from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import create_access_token, verify_password
from app.deps import current_user
from app.models import User
from app.schemas import LoginRequest

router = APIRouter(prefix="/auth", tags=["Autenticação"])


@router.post("/login")
def login(request: LoginRequest, db: Session = Depends(get_db)):
    # 1. Busca o e-mail no PostgreSQL.
    # 2. Verifica a senha contra o hash bcrypt.
    # 3. Retorna JWT que será usado nas próximas chamadas do Streamlit.
    user = db.query(User).filter(User.email == request.email.lower()).first()
    if not user or not verify_password(request.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail ou senha inválidos")
    return {"access_token": create_access_token(user.id, user.role), "token_type": "bearer"}


@router.get("/me")
def me(user: User = Depends(current_user)):
    # Exemplo de rota protegida: current_user só chega aqui após validar o JWT.
    return {"id": user.id, "name": user.full_name, "email": user.email, "role": user.role, "area": user.area}
