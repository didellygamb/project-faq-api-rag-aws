# Os grupos são criados primeiro sem regras. As regras separadas evitam uma
# dependência circular entre ALB e EC2 e tornam o fluxo permitido explícito.
resource "aws_security_group" "alb" {
  name        = "${var.app_name}-${var.environment}-alb"
  # Mantemos esta descricao ASCII igual a do recurso ja criado para que o
  # Terraform nao tente substituir o Security Group associado ao ALB.
  description = "Entrada HTTP de teste somente pelos IPs explicitamente permitidos"
  vpc_id      = aws_vpc.application.id
  tags        = { Name = "${var.app_name}-alb-sg" }
}

resource "aws_security_group" "application" {
  name        = "${var.app_name}-${var.environment}-app"
  description = "Private EC2 receives Streamlit only from ALB"
  vpc_id      = aws_vpc.application.id
  tags        = { Name = "${var.app_name}-app-sg" }
}

resource "aws_security_group" "database" {
  name        = "${var.app_name}-${var.environment}-rds"
  description = "Private PostgreSQL accepts only application EC2"
  vpc_id      = aws_vpc.application.id
  tags        = { Name = "${var.app_name}-rds-sg" }
}

resource "aws_vpc_security_group_ingress_rule" "alb_http_allowed" {
  security_group_id = aws_security_group.alb.id
  description       = "TCP 8501 from allowed personal IP"
  cidr_ipv4         = var.allowed_cidr_blocks[0]
  from_port         = 8501
  to_port           = 8501
  ip_protocol       = "tcp"
}

# Cria uma regra adicional para cada IP/faixa explicitamente permitido.
resource "aws_vpc_security_group_ingress_rule" "alb_http_extra_allowed" {
  for_each          = toset(slice(var.allowed_cidr_blocks, 1, length(var.allowed_cidr_blocks)))
  security_group_id = aws_security_group.alb.id
  description       = "TCP 8501 from explicitly allowed IP"
  cidr_ipv4         = each.value
  from_port         = 8501
  to_port           = 8501
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "alb_to_streamlit" {
  security_group_id            = aws_security_group.alb.id
  description                  = "ALB forwards only to EC2 Streamlit"
  referenced_security_group_id = aws_security_group.application.id
  from_port                    = 8501
  to_port                      = 8501
  ip_protocol                  = "tcp"
}

resource "aws_vpc_security_group_ingress_rule" "streamlit_from_alb" {
  security_group_id            = aws_security_group.application.id
  description                  = "Streamlit receives only from load balancer"
  referenced_security_group_id = aws_security_group.alb.id
  from_port                    = 8501
  to_port                      = 8501
  ip_protocol                  = "tcp"
}

# Sem regra de entrada para SSH, 8000, 11434, 5432 ou 8001 na EC2.
resource "aws_vpc_security_group_egress_rule" "app_https" {
  security_group_id = aws_security_group.application.id
  description       = "HTTPS outbound for updates Docker S3 SSM CloudWatch"
  cidr_ipv4         = "0.0.0.0/0"
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "app_to_rds" {
  security_group_id            = aws_security_group.application.id
  description                  = "PostgreSQL only to this application RDS"
  referenced_security_group_id = aws_security_group.database.id
  from_port                    = 5432
  to_port                      = 5432
  ip_protocol                  = "tcp"
}

resource "aws_vpc_security_group_egress_rule" "app_dns" {
  security_group_id = aws_security_group.application.id
  description       = "VPC DNS"
  cidr_ipv4         = var.vpc_cidr
  from_port         = 53
  to_port           = 53
  ip_protocol       = "udp"
}

resource "aws_vpc_security_group_ingress_rule" "rds_from_app" {
  security_group_id            = aws_security_group.database.id
  description                  = "PostgreSQL from application EC2"
  referenced_security_group_id = aws_security_group.application.id
  from_port                    = 5432
  to_port                      = 5432
  ip_protocol                  = "tcp"
}
