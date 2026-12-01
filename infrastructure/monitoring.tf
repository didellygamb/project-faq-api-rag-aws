# A EC2 envia stdout/stderr da API; o filtro soma apenas eventos de requisição.
resource "aws_cloudwatch_log_group" "api_requests" {
  name              = "/central-faq-rag/production/api"
  retention_in_days = 14
}

resource "aws_cloudwatch_log_metric_filter" "api_requests" {
  name           = "central-faq-api-request-count"
  log_group_name = aws_cloudwatch_log_group.api_requests.name
  pattern        = "{ $.event = \"api_request\" }"
  metric_transformation {
    name          = "TotalRequisicoesAPI"
    namespace     = "CentralFAQ/API"
    value         = "1"
    default_value = 0
    unit          = "Count"
  }
}

resource "aws_cloudwatch_dashboard" "application" {
  dashboard_name = "${var.app_name}-${var.environment}"
  dashboard_body = jsonencode({
    widgets = [
      {
        type   = "metric"
        width  = 12
        height = 6
        properties = {
          title  = "EC2 — CPU e status"
          region = var.aws_region
          view   = "timeSeries"
          metrics = [
            ["AWS/EC2", "CPUUtilization", "InstanceId", aws_instance.application.id, { stat = "Average" }],
            ["AWS/EC2", "StatusCheckFailed", "InstanceId", aws_instance.application.id, { stat = "Maximum" }],
          ]
        }
      },
      {
        type   = "metric"
        width  = 12
        height = 6
        properties = {
          title  = "EC2 — memória, disco e rede"
          region = var.aws_region
          view   = "timeSeries"
          metrics = [
            ["CentralFAQ/EC2", "mem_used_percent", "InstanceId", aws_instance.application.id, { stat = "Average" }],
            ["CentralFAQ/EC2", "disk_used_percent", "InstanceId", aws_instance.application.id, "path", "/", "device", "xvda1", "fstype", "xfs", { stat = "Average" }],
            ["AWS/EC2", "NetworkIn", "InstanceId", aws_instance.application.id, { stat = "Sum", yAxis = "right" }],
            ["AWS/EC2", "NetworkOut", "InstanceId", aws_instance.application.id, { stat = "Sum", yAxis = "right" }],
          ]
        }
      },
      {
        type   = "metric"
        width  = 12
        height = 6
        properties = {
          title  = "ALB — saúde e respostas"
          region = var.aws_region
          view   = "timeSeries"
          metrics = [
            ["AWS/ApplicationELB", "HealthyHostCount", "TargetGroup", aws_lb_target_group.streamlit.arn_suffix, "LoadBalancer", aws_lb.internal.arn_suffix],
            ["AWS/ApplicationELB", "HTTPCode_Target_5XX_Count", "TargetGroup", aws_lb_target_group.streamlit.arn_suffix, "LoadBalancer", aws_lb.internal.arn_suffix],
            ["AWS/ApplicationELB", "TargetResponseTime", "TargetGroup", aws_lb_target_group.streamlit.arn_suffix, "LoadBalancer", aws_lb.internal.arn_suffix],
          ]
        }
      },
      {
        type   = "metric"
        width  = 12
        height = 6
        properties = {
          title  = "RDS — CPU, conexões e armazenamento"
          region = var.aws_region
          view   = "timeSeries"
          metrics = [
            ["AWS/RDS", "CPUUtilization", "DBInstanceIdentifier", aws_db_instance.postgres.id],
            ["AWS/RDS", "DatabaseConnections", "DBInstanceIdentifier", aws_db_instance.postgres.id],
            ["AWS/RDS", "FreeStorageSpace", "DBInstanceIdentifier", aws_db_instance.postgres.id, { yAxis = "right" }],
          ]
        }
      },
    ]
  })
}

resource "aws_cloudwatch_metric_alarm" "ec2_status" {
  alarm_name          = "${var.app_name}-${var.environment}-ec2-status-failed"
  alarm_description   = "A instância da Central FAQ falhou em uma verificação de status."
  namespace           = "AWS/EC2"
  metric_name         = "StatusCheckFailed"
  statistic           = "Maximum"
  period              = 300
  evaluation_periods  = 2
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  dimensions          = { InstanceId = aws_instance.application.id }
}
