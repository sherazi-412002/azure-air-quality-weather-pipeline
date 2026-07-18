output "resource_group_name" {
  value = azurerm_resource_group.this.name
}

output "storage_account_name" {
  value = azurerm_storage_account.datalake.name
}

output "data_lake_containers" {
  value = [for c in azurerm_storage_data_lake_gen2_filesystem.containers : c.name]
}

output "databricks_workspace_url" {
  value = azurerm_databricks_workspace.this.workspace_url
}

output "databricks_workspace_id" {
  value = azurerm_databricks_workspace.this.workspace_id
}

output "key_vault_uri" {
  value = azurerm_key_vault.this.vault_uri
}

output "container_registry_login_server" {
  value = azurerm_container_registry.this.login_server
}
