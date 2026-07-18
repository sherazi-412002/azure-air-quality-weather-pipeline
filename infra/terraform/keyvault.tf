# Central secret store for API keys (OpenWeather, OpenAQ), storage keys, and
# the Databricks PAT/service-principal secret used by Kestra + dbt to trigger jobs.
resource "azurerm_key_vault" "this" {
  name                = var.key_vault_name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location
  tenant_id           = var.tenant_id
  sku_name            = "standard"

  purge_protection_enabled   = false
  soft_delete_retention_days = 7

  tags = var.tags
}

resource "azurerm_key_vault_access_policy" "admin" {
  key_vault_id = azurerm_key_vault.this.id
  tenant_id    = var.tenant_id
  object_id    = var.object_id

  secret_permissions = [
    "Get", "List", "Set", "Delete", "Purge", "Recover"
  ]
}

# Placeholders — set real values with:
#   terraform apply -var="openweather_api_key=..." -var="databricks_pat=..."
# or via a *.auto.tfvars file that is git-ignored.
resource "azurerm_key_vault_secret" "openweather_api_key" {
  name         = "openweather-api-key"
  value        = var.openweather_api_key
  key_vault_id = azurerm_key_vault.this.id

  depends_on = [azurerm_key_vault_access_policy.admin]
}

resource "azurerm_key_vault_secret" "openaq_api_key" {
  name         = "openaq-api-key"
  value        = var.openaq_api_key
  key_vault_id = azurerm_key_vault.this.id

  depends_on = [azurerm_key_vault_access_policy.admin]
}

resource "azurerm_key_vault_secret" "storage_primary_key" {
  name         = "datalake-primary-access-key"
  value        = azurerm_storage_account.datalake.primary_access_key
  key_vault_id = azurerm_key_vault.this.id

  depends_on = [azurerm_key_vault_access_policy.admin]
}
