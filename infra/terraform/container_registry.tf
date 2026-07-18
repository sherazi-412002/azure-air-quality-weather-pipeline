# Optional: only needed once you push the Kestra/dlt/dashboard images somewhere
# other than your local Docker engine (e.g. deploying Streamlit to Azure).
# Comment this whole file out if everything stays on your local Docker host.
resource "azurerm_container_registry" "this" {
  name                = "acr${var.project}${var.environment}"
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location
  sku                 = "Basic"
  admin_enabled       = true

  tags = var.tags
}
