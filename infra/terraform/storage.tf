# Azure Data Lake Storage Gen2 — holds raw ingested data only (the `raw`
# container). Bronze/Silver/Gold are managed Delta tables owned by Databricks
# (Hive metastore) — see databricks/notebooks — not folders in this account.
resource "azurerm_storage_account" "datalake" {
  name                     = var.storage_account_name
  resource_group_name      = azurerm_resource_group.this.name
  location                 = azurerm_resource_group.this.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  account_kind             = "StorageV2"
  is_hns_enabled           = true # enables hierarchical namespace -> ADLS Gen2

  min_tls_version           = "TLS1_2"
  allow_nested_items_to_be_public = false

  tags = var.tags
}

resource "azurerm_storage_data_lake_gen2_filesystem" "containers" {
  for_each           = toset(var.data_lake_containers)
  name               = each.value
  storage_account_id = azurerm_storage_account.datalake.id
}
