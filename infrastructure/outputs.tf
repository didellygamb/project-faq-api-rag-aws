output "application_url" {
  description = "URL HTTP temporaria na porta 8501. O ALB so aceita os IPs definidos em allowed_cidr_blocks."
  value       = "http://${aws_lb.internal.dns_name}:8501"
}

output "alb_dns_name" {
  description = "DNS do Load Balancer usado no teste pessoal."
  value       = aws_lb.internal.dns_name
}

output "ec2_instance_id" {
  description = "ID para abrir uma sessão gerenciada via Systems Manager, sem SSH."
  value       = aws_instance.application.id
}

output "documents_bucket_name" {
  description = "Bucket privado que armazena PDFs originais enviados pelos gestores."
  value       = aws_s3_bucket.documents.id
}

output "releases_bucket_name" {
  description = "Bucket privado que armazena o ZIP do código implantado na EC2."
  value       = aws_s3_bucket.releases.id
}

output "cloudwatch_dashboard_name" {
  description = "Nome do dashboard de acompanhamento operacional."
  value       = aws_cloudwatch_dashboard.application.dashboard_name
}

