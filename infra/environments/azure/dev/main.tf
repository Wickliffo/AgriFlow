
data "azurerm_client_config" "current" {}

resource "random_string" "suffix" {
  length  = 5
  special = false
  upper   = false
}

locals {
  name = "agriflow-${var.environment}"

  common_tags = {
    Project     = "AgriFlow"
    Environment = var.environment
    ManagedBy   = "Terraform"
    Owner       = var.owner
  }

  acr_name                  = "agriflow${random_string.suffix.result}acr"
  kv_name                   = "agriflow-${random_string.suffix.result}-kv"
  servicebus_namespace_name = "${local.name}-sb-${random_string.suffix.result}"
  servicebus_fqdn           = "${local.servicebus_namespace_name}.servicebus.windows.net"
}

# ------------------------------------------------------------
# Resource group
# ------------------------------------------------------------

resource "azurerm_resource_group" "this" {
  name     = "rg-${local.name}"
  location = var.location
  tags     = local.common_tags
}

# ------------------------------------------------------------
# Networking
# ------------------------------------------------------------

resource "azurerm_virtual_network" "this" {
  name                = "${local.name}-vnet"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  address_space       = ["10.40.0.0/16"]

  tags = local.common_tags
}

resource "azurerm_subnet" "container_apps" {
  name                 = "snet-container-apps"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.40.0.0/23"]

  delegation {
    name = "container-apps-delegation"

    service_delegation {
      name = "Microsoft.App/environments"

      actions = [
        "Microsoft.Network/virtualNetworks/subnets/join/action"
      ]
    }
  }
}

resource "azurerm_subnet" "postgres" {
  name                 = "snet-postgres"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.40.2.0/28"]
  service_endpoints    = ["Microsoft.Storage"]

  delegation {
    name = "postgres-flexible-server"

    service_delegation {
      name = "Microsoft.DBforPostgreSQL/flexibleServers"

      actions = [
        "Microsoft.Network/virtualNetworks/subnets/join/action"
      ]
    }
  }
}

# ------------------------------------------------------------
# PostgreSQL private DNS
# ------------------------------------------------------------

resource "azurerm_private_dns_zone" "postgres" {
  name                = "agriflow.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.this.name

  tags = local.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "postgres" {
  name                  = "${local.name}-postgres-dns-link"
  resource_group_name   = azurerm_resource_group.this.name
  private_dns_zone_name = azurerm_private_dns_zone.postgres.name
  virtual_network_id    = azurerm_virtual_network.this.id

  registration_enabled = false

  tags = local.common_tags
}

# ------------------------------------------------------------
# Database credentials
# ------------------------------------------------------------

resource "random_password" "database" {
  length           = 32
  special          = true
  override_special = "!#$%&*()-_=+[]{}<>:?"
}

# ------------------------------------------------------------
# PostgreSQL Flexible Server
# ------------------------------------------------------------

resource "azurerm_postgresql_flexible_server" "this" {
  name                = "${local.name}-postgres-${random_string.suffix.result}"
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  version = "16"
  zone    = "1"

  delegated_subnet_id = azurerm_subnet.postgres.id
  private_dns_zone_id = azurerm_private_dns_zone.postgres.id

  administrator_login    = "agriflowadmin"
  administrator_password = random_password.database.result

  sku_name   = var.postgres_sku
  storage_mb = var.postgres_storage_mb

  backup_retention_days         = var.postgres_backup_retention_days
  public_network_access_enabled = false

  depends_on = [
    azurerm_private_dns_zone_virtual_network_link.postgres
  ]

  tags = local.common_tags
}

resource "azurerm_postgresql_flexible_server_database" "this" {
  name      = "agriflow"
  server_id = azurerm_postgresql_flexible_server.this.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

# ------------------------------------------------------------
# Azure Container Registry
# ------------------------------------------------------------

resource "azurerm_container_registry" "this" {
  name                = local.acr_name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  sku           = "Basic"
  admin_enabled = false

  tags = local.common_tags
}

# ------------------------------------------------------------
# Managed identity
# ------------------------------------------------------------

resource "azurerm_user_assigned_identity" "application" {
  name                = "${local.name}-application-identity"
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  tags = local.common_tags
}

resource "azurerm_role_assignment" "acr_pull" {
  scope                = azurerm_container_registry.this.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.application.principal_id
}

resource "azurerm_role_assignment" "servicebus_sender" {
  scope                = azurerm_servicebus_queue.events.id
  role_definition_name = "Azure Service Bus Data Sender"
  principal_id         = azurerm_user_assigned_identity.application.principal_id
}

resource "azurerm_role_assignment" "servicebus_receiver" {
  scope                = azurerm_servicebus_queue.events.id
  role_definition_name = "Azure Service Bus Data Receiver"
  principal_id         = azurerm_user_assigned_identity.application.principal_id
}

# ------------------------------------------------------------
# Service Bus
# ------------------------------------------------------------

resource "azurerm_servicebus_namespace" "this" {
  name                = local.servicebus_namespace_name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  sku      = var.servicebus_sku
  capacity = 0

  tags = local.common_tags
}

resource "azurerm_servicebus_queue" "events" {
  name         = "agriflow-events"
  namespace_id = azurerm_servicebus_namespace.this.id

  max_delivery_count                   = 5
  lock_duration                        = "PT1M"
  dead_lettering_on_message_expiration = true
  default_message_ttl                  = "P14D"
}

# Service Bus automatically provides a dead-letter subqueue.
# No separate DLQ resource is required.

# ------------------------------------------------------------
# Key Vault
# ------------------------------------------------------------

resource "azurerm_key_vault" "this" {
  name                = local.kv_name
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  tenant_id           = data.azurerm_client_config.current.tenant_id

  sku_name                   = "standard"
  rbac_authorization_enabled = false

  soft_delete_retention_days = 7
  purge_protection_enabled   = false

  access_policy {
    tenant_id = data.azurerm_client_config.current.tenant_id
    object_id = data.azurerm_client_config.current.object_id

    secret_permissions = [
      "Get",
      "List",
      "Set",
      "Delete",
      "Recover",
      "Purge"
    ]
  }

  access_policy {
    tenant_id = data.azurerm_client_config.current.tenant_id
    object_id = azurerm_user_assigned_identity.application.principal_id

    secret_permissions = [
      "Get"
    ]
  }

  tags = local.common_tags
}

resource "azurerm_key_vault_secret" "database_password" {
  name         = "database-password"
  value        = random_password.database.result
  key_vault_id = azurerm_key_vault.this.id
}

# ------------------------------------------------------------
# Monitoring
# ------------------------------------------------------------

resource "azurerm_log_analytics_workspace" "this" {
  name                = "${local.name}-logs"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name

  sku               = "PerGB2018"
  retention_in_days = 30

  tags = local.common_tags
}

# ------------------------------------------------------------
# Container Apps environment
# ------------------------------------------------------------

resource "azurerm_container_app_environment" "this" {
  name                = "${local.name}-environment"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name

  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id
  infrastructure_subnet_id   = azurerm_subnet.container_apps.id

  tags = local.common_tags
}

# ------------------------------------------------------------
# GitHub Actions federation
# ------------------------------------------------------------

resource "azurerm_federated_identity_credential" "github" {
  name      = "github-${var.github_branch}"
  parent_id = azurerm_user_assigned_identity.application.id

  audience = [
    "api://AzureADTokenExchange"
  ]

  issuer  = "https://token.actions.githubusercontent.com"
  subject = "repo:${var.github_repository}:ref:refs/heads/${var.github_branch}"
}

# ------------------------------------------------------------
# Container Apps
#
# Disabled initially. Build and push both images to ACR first.
# Then set deploy_container_apps = true.
# ------------------------------------------------------------

resource "azurerm_container_app" "api" {
  count = var.deploy_container_apps ? 1 : 0

  name                         = "${local.name}-api"
  resource_group_name          = azurerm_resource_group.this.name
  container_app_environment_id = azurerm_container_app_environment.this.id
  revision_mode                = "Single"

  identity {
    type = "UserAssigned"

    identity_ids = [
      azurerm_user_assigned_identity.application.id
    ]
  }

  registry {
    server   = azurerm_container_registry.this.login_server
    identity = azurerm_user_assigned_identity.application.id
  }

  secret {
    name                = "database-password"
    key_vault_secret_id = azurerm_key_vault_secret.database_password.versionless_id
    identity            = azurerm_user_assigned_identity.application.id
  }

  template {
    min_replicas = 1
    max_replicas = 2

    container {
      name   = "api"
      image  = "${azurerm_container_registry.this.login_server}/api:${var.api_image_tag}"
      cpu    = 0.5
      memory = "1Gi"

      env {
        name  = "APP_ENV"
        value = var.environment
      }

      env {
        name  = "LOG_LEVEL"
        value = "INFO"
      }

      env {
        name  = "PAYMENT_PROVIDER"
        value = "simulated"
      }

      env {
        name  = "QUEUE_BACKEND"
        value = "servicebus"
      }

      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.application.client_id
      }

      env {
        name  = "SERVICEBUS_FULLY_QUALIFIED_NAMESPACE"
        value = local.servicebus_fqdn
      }

      env {
        name  = "SERVICEBUS_QUEUE_NAME"
        value = azurerm_servicebus_queue.events.name
      }

      env {
        name  = "DB_HOST"
        value = azurerm_postgresql_flexible_server.this.fqdn
      }

      env {
        name  = "DB_PORT"
        value = "5432"
      }

      env {
        name  = "DB_NAME"
        value = azurerm_postgresql_flexible_server_database.this.name
      }

      env {
        name  = "DB_USER"
        value = azurerm_postgresql_flexible_server.this.administrator_login
      }

      env {
        name        = "DB_PASSWORD"
        secret_name = "database-password"
      }
    }
  }

  ingress {
    external_enabled = true
    target_port      = 8000
    transport        = "auto"

    traffic_weight {
      percentage      = 100
      latest_revision = true
    }
  }

  depends_on = [
    azurerm_role_assignment.acr_pull,
    azurerm_role_assignment.servicebus_sender,
    azurerm_role_assignment.servicebus_receiver
  ]

  tags = local.common_tags
}

resource "azurerm_container_app" "worker" {
  count = var.deploy_container_apps ? 1 : 0

  name                         = "${local.name}-worker"
  resource_group_name          = azurerm_resource_group.this.name
  container_app_environment_id = azurerm_container_app_environment.this.id
  revision_mode                = "Single"

  identity {
    type = "UserAssigned"

    identity_ids = [
      azurerm_user_assigned_identity.application.id
    ]
  }

  registry {
    server   = azurerm_container_registry.this.login_server
    identity = azurerm_user_assigned_identity.application.id
  }

  secret {
    name                = "database-password"
    key_vault_secret_id = azurerm_key_vault_secret.database_password.versionless_id
    identity            = azurerm_user_assigned_identity.application.id
  }

  template {
    min_replicas = 1
    max_replicas = 1

    container {
      name    = "worker"
      image   = "${azurerm_container_registry.this.login_server}/worker:${var.worker_image_tag}"
      cpu     = 0.5
      memory  = "1Gi"
      command = ["python", "-m", "app.workers.main"]

      env {
        name  = "APP_ENV"
        value = var.environment
      }

      env {
        name  = "LOG_LEVEL"
        value = "INFO"
      }

      env {
        name  = "PAYMENT_PROVIDER"
        value = "simulated"
      }

      env {
        name  = "QUEUE_BACKEND"
        value = "servicebus"
      }

      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.application.client_id
      }

      env {
        name  = "SERVICEBUS_FULLY_QUALIFIED_NAMESPACE"
        value = local.servicebus_fqdn
      }

      env {
        name  = "SERVICEBUS_QUEUE_NAME"
        value = azurerm_servicebus_queue.events.name
      }

      env {
        name  = "DB_HOST"
        value = azurerm_postgresql_flexible_server.this.fqdn
      }

      env {
        name  = "DB_PORT"
        value = "5432"
      }

      env {
        name  = "DB_NAME"
        value = azurerm_postgresql_flexible_server_database.this.name
      }

      env {
        name  = "DB_USER"
        value = azurerm_postgresql_flexible_server.this.administrator_login
      }

      env {
        name        = "DB_PASSWORD"
        secret_name = "database-password"
      }
    }
  }

  depends_on = [
    azurerm_role_assignment.acr_pull,
    azurerm_role_assignment.servicebus_sender,
    azurerm_role_assignment.servicebus_receiver
  ]

  tags = local.common_tags
}

# ------------------------------------------------------------
# One-off database migration job
# ------------------------------------------------------------

resource "azurerm_container_app_job" "database_migration" {
  name                         = "${local.name}-database-migration"
  location                     = azurerm_resource_group.this.location
  resource_group_name          = azurerm_resource_group.this.name
  container_app_environment_id = azurerm_container_app_environment.this.id

  replica_timeout_in_seconds = 900
  replica_retry_limit        = 0

  manual_trigger_config {
    parallelism              = 1
    replica_completion_count = 1
  }

  identity {
    type = "UserAssigned"

    identity_ids = [
      azurerm_user_assigned_identity.application.id
    ]
  }

  registry {
    server   = azurerm_container_registry.this.login_server
    identity = azurerm_user_assigned_identity.application.id
  }

  secret {
    name                = "database-password"
    key_vault_secret_id = azurerm_key_vault_secret.database_password.versionless_id
    identity            = azurerm_user_assigned_identity.application.id
  }

  template {
    container {
      name    = "database-migration"
      image   = "${azurerm_container_registry.this.login_server}/api:${var.api_image_tag}"
      cpu     = 0.5
      memory  = "1Gi"
      command = ["alembic"]
      args    = ["upgrade", "head"]

      env {
        name  = "APP_ENV"
        value = var.environment
      }

      env {
        name  = "DB_HOST"
        value = azurerm_postgresql_flexible_server.this.fqdn
      }

      env {
        name  = "DB_PORT"
        value = "5432"
      }

      env {
        name  = "DB_NAME"
        value = azurerm_postgresql_flexible_server_database.this.name
      }

      env {
        name  = "DB_USER"
        value = azurerm_postgresql_flexible_server.this.administrator_login
      }

      env {
        name        = "DB_PASSWORD"
        secret_name = "database-password"
      }
    }
  }

  depends_on = [
    azurerm_role_assignment.acr_pull
  ]

  tags = local.common_tags
}
