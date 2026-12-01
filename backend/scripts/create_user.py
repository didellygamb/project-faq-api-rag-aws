"""Cria um usuário corporativo diretamente no PostgreSQL, sem tela pública."""

import argparse
from getpass import getpass
from pathlib import Path
import sys

from sqlalchemy.orm import Session

# O script é executado como arquivo (não como módulo) dentro do container.
# Por isso incluímos /app/backend no caminho antes dos imports da aplicação.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import User


def main() -> None:
    parser = argparse.ArgumentParser(description="Cadastro administrativo de usuário da Central FAQ")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    parser.add_argument("--area", required=True)
    parser.add_argument("--role", required=True, choices=("viewer", "manager", "admin"))
    args = parser.parse_args()

    # A senha é solicitada de forma interativa para não ficar salva no histórico
    # do terminal, em arquivo de comando ou em log de automação.
    password = getpass("Senha inicial: ")
    confirmation = getpass("Repita a senha: ")
    if not password or password != confirmation:
        raise SystemExit("As senhas não coincidem.")

    db: Session = SessionLocal()
    try:
        if db.query(User).filter(User.email == args.email.lower()).first():
            raise SystemExit("Já existe um usuário com este e-mail.")
        db.add(
            User(
                email=args.email.lower(),
                full_name=args.name,
                area=args.area,
                role=args.role,
                password_hash=hash_password(password),
            )
        )
        db.commit()
        print(f"Usuário {args.email.lower()} criado com papel {args.role}.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
