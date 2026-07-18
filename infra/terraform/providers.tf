terraform {
  required_version = ">= 1.6.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.100"
    }
    databricks = {
      source  = "databricks/databricks"
      version = "~> 1.45"
    }
  }

  # Uncomment once you have a storage backend for shared/team state.
  # backend "azurerm" {
  #   resource_group_name  = "rg-tfstate"
  #   storage_account_name = "sttfstateairquality"
  #   container_name       = "tfstate"
  #   key                  = "air-quality-pipeline.tfstate"
  # }
}

provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy    = true
      recover_soft_deleted_key_vaults = true
    }
  }
}

# Configured against the workspace created by the azurerm_databricks_workspace
# resource. Requires ARM_* auth env vars to already be set (see README).
provider "databricks" {
  host = azurerm_databricks_workspace.this.workspace_url
}
