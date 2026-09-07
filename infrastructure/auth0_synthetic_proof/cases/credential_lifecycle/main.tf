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

variable "login_secret" {
  type      = string
  ephemeral = true
  sensitive = true
}

variable "credential_version" {
  type = number

  validation {
    condition     = contains([1, 2], var.credential_version)
    error_message = "Credential version must be 1 or 2."
  }
}

provider "auth0" {
  domain              = var.domain
  api_token           = var.provisioning_token
  debug               = false
  cli_login           = false
  dynamic_credentials = false
}

resource "auth0_client" "synthetic" {
  name            = "gmi-synthetic-client"
  app_type        = "regular_web"
  is_first_party  = true
  oidc_conformant = true
  grant_types     = ["authorization_code"]

  jwt_configuration {
    alg = "RS256"
  }
}

resource "auth0_client_credentials" "synthetic" {
  client_id                = auth0_client.synthetic.id
  authentication_method    = "client_secret_basic"
  client_secret_wo         = var.login_secret
  client_secret_wo_version = var.credential_version
}
