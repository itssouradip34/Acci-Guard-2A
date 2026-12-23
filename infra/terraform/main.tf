# Portable AWS Mumbai (ap-south-1) Terraform skeleton — DO NOT APPLY without department approval,
# MeitY empanelment verification, and data-residency sign-off.
terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  type    = string
  default = "ap-south-1"
}

variable "environment" {
  type    = string
  default = "pilot"
}

provider "aws" {
  region = var.aws_region
  # Use IAM role assumption / SSO — NEVER static root keys.
}

resource "aws_kms_key" "krsip_data" {
  description             = "KRSIP envelope encryption key (${var.environment})"
  deletion_window_in_days = 30
  enable_key_rotation     = true
}

resource "aws_s3_bucket" "evidence" {
  bucket = "krsip-evidence-${var.environment}-ap-south-1"
}

resource "aws_s3_bucket_server_side_encryption_configuration" "evidence_enc" {
  bucket = aws_s3_bucket.evidence.id
  rule {
    apply_server_side_encryption_by_default {
      kms_master_key_id = aws_kms_key.krsip_data.arn
      sse_algorithm     = "aws:kms"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "evidence_block" {
  bucket                  = aws_s3_bucket.evidence.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_secretsmanager_secret" "app_secrets" {
  name       = "krsip/${var.environment}/app-secrets"
  kms_key_id = aws_kms_key.krsip_data.arn
}

# TODO: Add private VPC subnets, RDS PostgreSQL Multi-AZ (encrypted), ElastiCache Redis, ECS/EKS services,
# WAF, CloudTrail, AWS Backup immutable vault, and private endpoints after department sign-off.
