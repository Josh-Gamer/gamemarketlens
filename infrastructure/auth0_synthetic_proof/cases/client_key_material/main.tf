terraform {
  required_version = "= 1.15.9"

  required_providers {
    auth0 = {
      source  = "auth0/auth0"
      version = "= 1.56.0"
    }
  }
}

variable "domain" {
  type = string
}

variable "provisioning_token" {
  type      = string
  ephemeral = true
  sensitive = true
}

variable "b2_encryption_config" {
  type      = map(string)
  nullable  = true
  default   = null
  sensitive = true
  ephemeral = false
}

provider "auth0" {
  domain              = var.domain
  api_token           = var.provisioning_token
  debug               = false
  cli_login           = false
  dynamic_credentials = false
}

resource "auth0_client" "synthetic" {
  name                                 = "gmi-synthetic-client"
  app_type                             = "regular_web"
  is_first_party                       = true
  oidc_conformant                      = true
  grant_types                          = ["authorization_code"]
  client_aliases                       = []
  allowed_logout_urls                  = []
  allowed_origins                      = []
  allowed_clients                      = []
  web_origins                          = []
  async_approval_notification_channels = []
  organization_discovery_methods       = []
  client_metadata                      = {}
  encryption_key                       = var.b2_encryption_config

  jwt_configuration {
    alg    = "RS256"
    scopes = {}
  }
}
