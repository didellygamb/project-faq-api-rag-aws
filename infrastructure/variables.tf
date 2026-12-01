variable "aws_region" {
  description = "Região AWS onde a aplicação será criada."
  type        = string
  default     = "us-east-2"
}

variable "app_name" {
  description = "Prefixo de nomes dos recursos AWS."
  type        = string
  default     = "central-faq-rag"
}

variable "environment" {
  description = "Ambiente lógico da aplicação."
  type        = string
  default     = "production"
}

variable "vpc_cidr" {
  description = "Bloco CIDR exclusivo da VPC desta aplicação; escolha uma faixa que não conflite com sua rede local."
  type        = string
  default     = "10.60.0.0/16"
}

variable "availability_zones" {
  description = "Duas zonas da região para sub-redes e RDS."
  type        = list(string)
  default     = ["us-east-2a", "us-east-2b"]
}

variable "public_subnet_cidrs" {
  description = "Sub-redes públicas usadas pelo NAT Gateway e pelo ALB de teste."
  type        = list(string)
  default     = ["10.60.0.0/24", "10.60.1.0/24"]
}

variable "private_app_subnet_cidrs" {
  description = "Sub-redes privadas da EC2 da aplicação."
  type        = list(string)
  default     = ["10.60.10.0/24", "10.60.11.0/24"]
}

variable "private_db_subnet_cidrs" {
  description = "Sub-redes privadas exclusivas do RDS."
  type        = list(string)
  default     = ["10.60.20.0/24", "10.60.21.0/24"]
}

variable "allowed_cidr_blocks" {
  description = "Faixas CIDR autorizadas a abrir o ALB. Para o teste pessoal, use somente seu IP público com /32."
  type        = list(string)

  validation {
    condition     = length(var.allowed_cidr_blocks) > 0 && !contains(var.allowed_cidr_blocks, "0.0.0.0/0")
    error_message = "Informe seu IP público com /32. Não use 0.0.0.0/0 no ambiente de teste."
  }
}

variable "instance_type" {
  description = "Tipo EC2. Ollama requer dimensionamento conforme o modelo e a memória disponíveis."
  type        = string
  default     = "t3.small"
}

variable "db_instance_class" {
  description = "Classe do RDS PostgreSQL."
  type        = string
  default     = "db.t4g.medium"
}

variable "postgres_engine_version" {
  description = "Versão do PostgreSQL. Null usa a versão padrão suportada pela região."
  type        = string
  default     = null
  nullable    = true
}

variable "rds_multi_az" {
  description = "Habilita standby Multi-AZ no RDS; aumenta disponibilidade e custo."
  type        = bool
  default     = false
}

variable "deletion_protection" {
  description = "Evita exclusão acidental do banco. Desabilite conscientemente antes de destruir o ambiente de estudo."
  type        = bool
  default     = true
}

variable "application_source_dir" {
  description = "Pasta raiz da aplicação a compactar e subir para o bucket de releases."
  type        = string
  # O Terraform deste projeto roda no container: o codigo e montado aqui.
  # Usar .. dentro de /workspace apontaria para / e incluiria /proc no ZIP.
  default     = "/application"
}

variable "enable_waf" {
  description = "Anexa um WAF regional ao ALB de teste. Não é necessário nesta validação pessoal."
  type        = bool
  default     = false
}
