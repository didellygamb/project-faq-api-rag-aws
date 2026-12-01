"""Persistência do PDF original em disco local ou em bucket privado S3."""

from pathlib import Path

import boto3

from app.core.config import get_settings


def store_pdf(data: bytes, storage_key: str) -> None:
    """Guarda o original sem expor credenciais no código.

    Na AWS, boto3 usa a role IAM associada à EC2. Assim, a aplicação não
    precisa armazenar chaves de acesso AWS em .env, banco ou repositório.
    """
    settings = get_settings()
    if settings.storage_backend == "s3":
        if not settings.s3_documents_bucket:
            raise RuntimeError("S3_DOCUMENTS_BUCKET é obrigatório quando STORAGE_BACKEND=s3")
        client = boto3.client("s3", region_name=settings.aws_region)
        client.put_object(
            Bucket=settings.s3_documents_bucket,
            Key=storage_key,
            Body=data,
            ContentType="application/pdf",
            ServerSideEncryption="AES256",
        )
        return

    # Fluxo local para estudo: o volume uploads_data mantém os arquivos mesmo
    # quando o container da API é recriado.
    path = Path(settings.uploads_dir) / storage_key
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
