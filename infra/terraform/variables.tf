variable "project" {
  description = "Short project slug used in resource names."
  type        = string
  default     = "airq"
}

variable "environment" {
  description = "Environment name (dev, stg, prod)."
  type        = string
  default     = "dev"
}

variable "location" {
  description = "Azure region for all resources."
  type        = string
  default     = "centralindia"
}

variable "resource_group_name" {
  description = "Name of the resource group that holds every resource in this stack."
  type        = string
  default     = "rg-airq-dev"
}

variable "storage_account_name" {
  description = "Globally-unique ADLS Gen2 storage account name (lowercase, no dashes, 3-24 chars)."
  type        = string
  default     = "sgairqdatalake"
}

variable "data_lake_containers" {
  description = <<-EOT
    Containers (filesystems) to create inside the ADLS Gen2 account. Only raw
    ingested data lives in the lake -- Bronze/Silver/Gold are managed Delta
    tables owned by Databricks (Hive metastore), not hand-built ADLS folders.
  EOT
  type        = list(string)
  default     = ["raw"]
}

variable "databricks_sku" {
  description = "Azure Databricks pricing tier: standard, premium, or trial."
  type        = string
  default     = "standard" # Hive metastore managed tables don't need Premium/Unity Catalog
}

variable "key_vault_name" {
  description = "Globally-unique Key Vault name (3-24 chars)."
  type        = string
  default     = "kv-airq-dev"
}

variable "tenant_id" {
  description = "Azure AD tenant ID (az account show --query tenantId)."
  type        = string
}

variable "object_id" {
  description = "Object ID of the user/service principal that should get Key Vault access (az ad signed-in-user show --query id)."
  type        = string
}

variable "openweather_api_key" {
  description = "OpenWeather API key, stored into Key Vault. Pass via -var or a *.auto.tfvars file, never commit it."
  type        = string
  sensitive   = true
  default     = ""
}

variable "openaq_api_key" {
  description = "OpenAQ v3 API key (required by every v3 endpoint), stored into Key Vault. Pass via -var or a *.auto.tfvars file, never commit it."
  type        = string
  sensitive   = true
  default     = ""
}

variable "tags" {
  description = "Common tags applied to every resource."
  type        = map(string)
  default = {
    project     = "air-quality-weather-pipeline"
    environment = "dev"
    managed_by  = "terraform"
  }
}
