# Consulta a AMI oficial mais recente do Amazon Linux 2023 com kernel 6.18.
# O parâmetro SSM evita fixar um ID de AMI, que muda entre regiões e releases.
data "aws_ssm_parameter" "amazon_linux_2023_kernel_618" {
  name = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-6.18-x86_64"
}

resource "aws_lb" "internal" {
  name = "${var.app_name}-${var.environment}"
  # O ALB é público para permitir o teste pelo navegador, mas o Security Group
  # libera HTTP somente do IP /32 do proprietário do projeto.
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = values(aws_subnet.public)[*].id
  idle_timeout       = 120
  tags               = { Name = "${var.app_name}-test-alb" }
}

resource "aws_lb_target_group" "streamlit" {
  name        = "${var.app_name}-${var.environment}-ui"
  port        = 8501
  protocol    = "HTTP"
  vpc_id      = aws_vpc.application.id
  target_type = "instance"

  health_check {
    enabled             = true
    path                = "/"
    protocol            = "HTTP"
    matcher             = "200-399"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }
}

resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.internal.arn
  # ALB trabalha com HTTP; o Security Group permite TCP 8501 somente do IP
  # pessoal. A EC2 continua privada e recebe o encaminhamento do ALB.
  port              = 8501
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.streamlit.arn
  }
}

resource "aws_instance" "application" {
  ami                         = data.aws_ssm_parameter.amazon_linux_2023_kernel_618.value
  instance_type               = var.instance_type
  subnet_id                   = values(aws_subnet.application)[0].id
  vpc_security_group_ids      = [aws_security_group.application.id]
  iam_instance_profile        = aws_iam_instance_profile.application.name
  associate_public_ip_address = false
  user_data_replace_on_change = true

  user_data = templatefile("${path.module}/user_data.sh.tftpl", {
    app_name       = var.app_name
    release_bucket = aws_s3_bucket.releases.id
    release_key    = aws_s3_object.application_release.key
    secret_arn     = aws_secretsmanager_secret.application.arn
    rds_secret_arn = aws_db_instance.postgres.master_user_secret[0].secret_arn
    aws_region     = var.aws_region
    rds_host       = aws_db_instance.postgres.address
  })

  metadata_options {
    http_endpoint = "enabled"
    http_tokens   = "required"
  }

  root_block_device {
    encrypted   = true
    volume_type = "gp3"
    volume_size = 50
  }

  tags = { Name = "${var.app_name}-${var.environment}-ec2" }
}

resource "aws_lb_target_group_attachment" "streamlit" {
  target_group_arn = aws_lb_target_group.streamlit.arn
  target_id        = aws_instance.application.id
  port             = 8501
}

# WAF é opcional porque o ALB de estudo já aceita somente o IP permitido. Ele
# adiciona proteção HTTP e custo; não é necessário para esta validação pessoal.
resource "aws_wafv2_web_acl" "internal" {
  count       = var.enable_waf ? 1 : 0
  name        = "${var.app_name}-${var.environment}-waf"
  scope       = "REGIONAL"
  description = "Proteção HTTP complementar para a Central FAQ"

  default_action {
    allow {}
  }

  rule {
    name     = "AWSManagedCommonRules"
    priority = 1
    override_action {
      none {}
    }
    statement {
      managed_rule_group_statement {
        name        = "AWSManagedRulesCommonRuleSet"
        vendor_name = "AWS"
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "AWSManagedCommonRules"
      sampled_requests_enabled   = true
    }
  }

  rule {
    name     = "RateLimit"
    priority = 2
    action {
      block {}
    }
    statement {
      rate_based_statement {
        limit              = 2000
        aggregate_key_type = "IP"
      }
    }
    visibility_config {
      cloudwatch_metrics_enabled = true
      metric_name                = "RateLimit"
      sampled_requests_enabled   = true
    }
  }

  visibility_config {
    cloudwatch_metrics_enabled = true
    metric_name                = "CentralFaqWaf"
    sampled_requests_enabled   = true
  }
}

resource "aws_wafv2_web_acl_association" "internal" {
  count        = var.enable_waf ? 1 : 0
  resource_arn = aws_lb.internal.arn
  web_acl_arn  = aws_wafv2_web_acl.internal[0].arn
}
