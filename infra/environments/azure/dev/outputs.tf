output "resource_group_name" {
  value = azurerm_resource_group.this.name
}

output "azure_region" {
  value = azurerm_resource_group.this.location
}

output "acr_name" {
  value = azurerm_container_registry.this.name
}

output "acr_login_server" {
  value = azurerm_container_registry.this.login_server
}

output "postgres_server_fqdn" {
  value = azurerm_postgresql_flexible_server.this.fqdn
}

output "postgres_database_name" {
  value = azurerm_postgresql_flexible_server_database.this.name
}

output "servicebus_namespace" {
  value = azurerm_servicebus_namespace.this.name
}

output "servicebus_queue_name" {
  value = azurerm_servicebus_queue.events.name
}

output "key_vault_name" {
  value = azurerm_key_vault.this.name
}

output "application_identity_client_id" {
  value = azurerm_user_assigned_identity.application.client_id
}

output "application_identity_principal_id" {
  value = azurerm_user_assigned_identity.application.principal_id
}

output "container_apps_environment_id" {
  value = azurerm_container_app_environment.this.id
}

output "api_url" {
  value = var.deploy_container_apps ? "https://${azurerm_container_app.api[0].ingress[0].fqdn}" : null
}

output "github_federated_identity_subject" {
  value = azurerm_federated_identity_credential.github.subject
}