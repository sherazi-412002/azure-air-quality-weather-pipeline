# Azure Databricks workspace. Reads raw data from the `raw` container in
# 01_bronze_ingest.py, then owns Bronze/Silver/Gold itself as managed Delta
# tables in the Hive metastore (CREATE SCHEMA + saveAsTable, no LOCATION) --
# Databricks manages that storage internally, it's not in this ADLS account.
#
# Note: there's no azurerm_databricks_access_connector here -- that resource
# is a Unity Catalog mechanism (grants a UC storage credential/external
# location access to a storage account) and isn't used on Hive metastore.
# Cluster access to `raw` is instead a storage-account-key Spark config,
# set via a Databricks secret scope -- see docs/azure_portal_setup.md step 3.
resource "azurerm_databricks_workspace" "this" {
  name                = "dbw-${var.project}-${var.environment}"
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location
  sku                 = var.databricks_sku

  tags = var.tags
}
