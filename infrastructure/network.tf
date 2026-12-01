locals {
  public_subnets = {
    for index, az in var.availability_zones : az => var.public_subnet_cidrs[index]
  }
  app_subnets = {
    for index, az in var.availability_zones : az => var.private_app_subnet_cidrs[index]
  }
  db_subnets = {
    for index, az in var.availability_zones : az => var.private_db_subnet_cidrs[index]
  }
}

resource "aws_vpc" "application" {
  cidr_block           = var.vpc_cidr
  enable_dns_hostnames = true
  enable_dns_support   = true
  tags                 = { Name = "${var.app_name}-${var.environment}-vpc" }
}

resource "aws_internet_gateway" "application" {
  vpc_id = aws_vpc.application.id
  tags   = { Name = "${var.app_name}-${var.environment}-igw" }
}

resource "aws_subnet" "public" {
  for_each                = local.public_subnets
  vpc_id                  = aws_vpc.application.id
  availability_zone       = each.key
  cidr_block              = each.value
  map_public_ip_on_launch = false
  tags                    = { Name = "${var.app_name}-public-${each.key}" }
}

resource "aws_subnet" "application" {
  for_each          = local.app_subnets
  vpc_id            = aws_vpc.application.id
  availability_zone = each.key
  cidr_block        = each.value
  tags              = { Name = "${var.app_name}-app-private-${each.key}" }
}

resource "aws_subnet" "database" {
  for_each          = local.db_subnets
  vpc_id            = aws_vpc.application.id
  availability_zone = each.key
  cidr_block        = each.value
  tags              = { Name = "${var.app_name}-db-private-${each.key}" }
}

resource "aws_route_table" "public" {
  vpc_id = aws_vpc.application.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.application.id
  }
}

resource "aws_route_table_association" "public" {
  for_each       = aws_subnet.public
  subnet_id      = each.value.id
  route_table_id = aws_route_table.public.id
}

# O NAT permite que a EC2 privada baixe imagens Docker, atualizações e modelos,
# sem aceitar nenhuma conexão iniciada pela internet.
resource "aws_eip" "nat" {
  domain = "vpc"
  tags   = { Name = "${var.app_name}-nat" }
}

resource "aws_nat_gateway" "application" {
  allocation_id = aws_eip.nat.id
  subnet_id     = values(aws_subnet.public)[0].id
  depends_on    = [aws_internet_gateway.application]
  tags          = { Name = "${var.app_name}-nat" }
}

resource "aws_route_table" "application_private" {
  vpc_id = aws_vpc.application.id
  route {
    cidr_block     = "0.0.0.0/0"
    nat_gateway_id = aws_nat_gateway.application.id
  }
}

resource "aws_route_table_association" "application_private" {
  for_each       = aws_subnet.application
  subnet_id      = each.value.id
  route_table_id = aws_route_table.application_private.id
}

