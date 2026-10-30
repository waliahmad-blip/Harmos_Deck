# Harmos AI — Terraform IaC (AWS EKS)
# USPTO Patent #63/915,788

provider "aws" {
  region = var.aws_region
}

terraform {
  required_version = ">= 1.5"
  backend "s3" {
    bucket = "harmos-terraform-state"
    key    = "production/terraform.tfstate"
    region = "us-east-1"
  }
}

module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.0"

  cluster_name    = "harmos-production"
  cluster_version = "1.30"
  vpc_id          = module.vpc.vpc_id
  subnet_ids      = module.vpc.private_subnets

  eks_managed_node_groups = {
    main = {
      min_size     = 3
      max_size     = 10
      desired_size = 3
      instance_types = ["c6i.xlarge"]
    }
  }
}

module "vpc" {
  source = "terraform-aws-modules/vpc/aws"
  name   = "harmos-vpc"
  cidr   = "10.0.0.0/16"
  azs    = ["us-east-1a", "us-east-1b", "us-east-1c"]
  private_subnets = ["10.0.1.0/24", "10.0.2.0/24", "10.0.3.0/24"]
  public_subnets  = ["10.0.101.0/24", "10.0.102.0/24", "10.0.103.0/24"]
  enable_nat_gateway = true
}

module "rds" {
  source  = "terraform-aws-modules/rds/aws"
  version = "~> 6.0"

  identifier = "harmos-postgres"
  engine     = "postgres"
  engine_version = "16"
  instance_class = "db.t3.medium"
  allocated_storage = 100
  db_name  = "harmos"
  username = "harmos_admin"
  port     = "5432"
  multi_az = true
  vpc_security_group_ids = [module.vpc.default_security_group_id]
  subnet_ids = module.vpc.private_subnets
}

module "elasticache" {
  source  = "terraform-aws-modules/elasticache/aws"
  version = "~> 1.0"

  cluster_id = "harmos-redis"
  engine     = "redis"
  node_type  = "cache.t3.micro"
  num_cache_nodes = 1
  subnet_ids = module.vpc.private_subnets
}

variable "aws_region" {
  default = "us-east-1"
}