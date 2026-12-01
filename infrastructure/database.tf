resource "random_password" "jwt" {
  length  = 48
  special = false
}

resource "aws_db_subnet_group" "application" {
  name       = "${var.app_name}-${var.environment}-db-subnets"
  subnet_ids = values(aws_subnet.database)[*].id
  tags       = { Name = "${var.app_name}-db-subnets" }
}

resource "aws_db_instance" "postgres" {
  identifier                  = "${var.app_name}-${var.environment}-postgres"
  engine                      = "postgres"
  engine_version              = var.postgres_engine_version
  instance_class              = var.db_instance_class
  allocated_storage           = 20
  storage_type                = "gp2"
  storage_encrypted           = true
  db_name                     = "centralfaq"
  username                    = "centralfaq"
  manage_master_user_password = true
  port                        = 5432
  publicly_accessible         = false
  multi_az                    = var.rds_multi_az
  # O plano gratuito da conta limita a retenção de backups. Para este ambiente
  # temporário de estudo, não mantemos backups automáticos do RDS.
  backup_retention_period         = 0
  deletion_protection             = var.deletion_protection
  skip_final_snapshot             = false
  final_snapshot_identifier       = "${var.app_name}-${var.environment}-final"
  auto_minor_version_upgrade      = true
  db_subnet_group_name            = aws_db_subnet_group.application.name
  vpc_security_group_ids          = [aws_security_group.database.id]
  copy_tags_to_snapshot           = true
  enabled_cloudwatch_logs_exports = ["postgresql", "upgrade"]
  tags                            = { Name = "${var.app_name}-postgres" }
}

resource "aws_secretsmanager_secret" "application" {
  name                    = "${var.app_name}/${var.environment}/runtime"
  recovery_window_in_days = 7
}

# Somente a EC2 lê este segredo pela role IAM. O .env de produção é montado
# em /opt durante o bootstrap, com permissões de arquivo restritas.
resource "aws_secretsmanager_secret_version" "application" {
  secret_id = aws_secretsmanager_secret.application.id
  secret_string = jsonencode({
    JWT_SECRET             = random_password.jwt.result
    DATABASE_HOST          = aws_db_instance.postgres.address
    DATABASE_NAME          = "centralfaq"
    OLLAMA_URL             = "http://ollama:11434"
    OLLAMA_LLM_MODEL       = "llama3.2:3b"
    OLLAMA_EMBEDDING_MODEL = "nomic-embed-text"
    STORAGE_BACKEND        = "s3"
    S3_DOCUMENTS_BUCKET    = aws_s3_bucket.documents.id
    AWS_REGION             = var.aws_region
    ALLOWED_ORIGINS        = "http://${aws_lb.internal.dns_name}:8501"
    SEED_DEMO_USERS        = "false"
  })
}
