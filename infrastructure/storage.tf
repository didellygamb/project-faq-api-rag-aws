resource "random_id" "suffix" {
  byte_length = 4
}

resource "aws_s3_bucket" "releases" {
  bucket = "${var.app_name}-${var.environment}-releases-${random_id.suffix.hex}"
  tags   = { Name = "${var.app_name}-releases" }
}

resource "aws_s3_bucket" "documents" {
  bucket = "${var.app_name}-${var.environment}-documents-${random_id.suffix.hex}"
  tags   = { Name = "${var.app_name}-documents" }
}

resource "aws_s3_bucket_public_access_block" "releases" {
  bucket                  = aws_s3_bucket.releases.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_public_access_block" "documents" {
  bucket                  = aws_s3_bucket.documents.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "releases" {
  bucket = aws_s3_bucket.releases.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_versioning" "documents" {
  bucket = aws_s3_bucket.documents.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "releases" {
  bucket = aws_s3_bucket.releases.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "releases" {
  bucket = aws_s3_bucket.releases.id
  rule {
    id     = "keep-recent-releases"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration { noncurrent_days = 30 }
  }
}

# O ZIP é criado no apply. Arquivos de ambiente, state do Terraform e caches
# são excluídos; credenciais nunca entram no artefato enviado ao S3.
data "archive_file" "application" {
  type        = "zip"
  source_dir  = var.application_source_dir
  # O ZIP nao pode ser criado dentro de source_dir (/application), pois o
  # provider tentaria percorrer o proprio arquivo durante a compactacao no
  # volume Docker. /tmp fica fora do codigo montado.
  output_path = "/tmp/${var.app_name}.zip"
  excludes = [
    ".env",
    ".env.aws",
    ".git",
    # Infraestrutura contém state, planos e variáveis; não é necessária na EC2.
    "infrastructure",
    ".aws",
    "__pycache__",
  ]
}

resource "aws_s3_object" "application_release" {
  bucket = aws_s3_bucket.releases.id
  key    = "releases/${var.app_name}.zip"
  source = data.archive_file.application.output_path
  etag   = data.archive_file.application.output_md5
  tags   = { Purpose = "application-release" }
}
