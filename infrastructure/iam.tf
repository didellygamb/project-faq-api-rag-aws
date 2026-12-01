data "aws_caller_identity" "current" {}
data "aws_partition" "current" {}

data "aws_iam_policy_document" "ec2_assume_role" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "application" {
  name               = "${var.app_name}-${var.environment}-ec2-role"
  assume_role_policy = data.aws_iam_policy_document.ec2_assume_role.json
}

data "aws_iam_policy_document" "application_access" {
  statement {
    sid     = "InvokeNovaMicroProfile"
    effect  = "Allow"
    actions = ["bedrock:InvokeModel"]
    resources = ["arn:${data.aws_partition.current.partition}:bedrock:${var.aws_region}:${data.aws_caller_identity.current.account_id}:inference-profile/us.amazon.nova-micro-v1:0"]
  }

  statement {
    sid     = "InvokeNovaMicroDestinations"
    effect  = "Allow"
    actions = ["bedrock:InvokeModel"]
    resources = [for region in ["us-east-1", "us-east-2", "us-west-2"] : "arn:${data.aws_partition.current.partition}:bedrock:${region}::foundation-model/amazon.nova-micro-v1:0"]
    condition {
      test     = "StringEquals"
      variable = "bedrock:InferenceProfileArn"
      values   = ["arn:${data.aws_partition.current.partition}:bedrock:${var.aws_region}:${data.aws_caller_identity.current.account_id}:inference-profile/us.amazon.nova-micro-v1:0"]
    }
  }
  statement {
    sid       = "ReadApplicationRelease"
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = ["${aws_s3_bucket.releases.arn}/releases/${var.app_name}.zip"]
  }

  statement {
    sid       = "ListReleaseBucket"
    effect    = "Allow"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.releases.arn]
  }

  statement {
    sid       = "StoreAndReadOriginalPDFs"
    effect    = "Allow"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${aws_s3_bucket.documents.arn}/originals/*"]
  }

  statement {
    sid       = "ListDocumentsBucket"
    effect    = "Allow"
    actions   = ["s3:ListBucket"]
    resources = [aws_s3_bucket.documents.arn]
  }

  statement {
    sid       = "ReadOnlyApplicationSecret"
    effect    = "Allow"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.application.arn]
  }

  statement {
    sid       = "ReadRdsGeneratedCredential"
    effect    = "Allow"
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_db_instance.postgres.master_user_secret[0].secret_arn]
  }
}

resource "aws_iam_policy" "application_access" {
  name   = "${var.app_name}-${var.environment}-runtime-access"
  policy = data.aws_iam_policy_document.application_access.json
}

resource "aws_iam_role_policy_attachment" "application_access" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.application_access.arn
}

# Administração sem SSH: Systems Manager permite sessão auditável e sem abrir
# a porta 22 para a internet.
resource "aws_iam_role_policy_attachment" "ssm" {
  role       = aws_iam_role.application.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy_attachment" "cloudwatch" {
  role       = aws_iam_role.application.name
  policy_arn = "arn:aws:iam::aws:policy/CloudWatchAgentServerPolicy"
}

resource "aws_iam_instance_profile" "application" {
  name = "${var.app_name}-${var.environment}-ec2-profile"
  role = aws_iam_role.application.name
}
