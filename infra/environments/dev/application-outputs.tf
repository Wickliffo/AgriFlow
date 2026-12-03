# Batch 13 — application deployment outputs
output "rds_endpoint" {
  value = aws_db_instance.this.address
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.this.name
}

output "api_load_balancer_dns" {
  value = aws_lb.this.dns_name
}

output "ecr_repository_urls" {
  value = module.ecr.repository_urls
}
