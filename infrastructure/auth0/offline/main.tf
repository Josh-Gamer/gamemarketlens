terraform {
  required_version = "= 1.15.9"

  required_providers {
    auth0 = {
      source  = "auth0/auth0"
      version = "= 1.56.0"
    }
  }
}

variable "execution_mode" {
  type    = string
  default = "offline"

  validation {
    condition     = var.execution_mode == "offline"
    error_message = "Only credential-free offline verification is supported."
  }
}

variable "profile" {
  type = object({
    client_identity        = string
    connection_id          = string
    connection_name        = string
    attestation_claim_name = string
  })
}

variable "artifact_path" {
  type = string

  validation {
    condition     = can(regex("^([A-Za-z]:/|/)", var.artifact_path)) && fileexists(var.artifact_path)
    error_message = "The reviewed artifact must already exist at an absolute scratch path."
  }
}

variable "artifact_sha256" {
  type = string

  validation {
    condition     = can(regex("^[0-9a-f]{64}$", var.artifact_sha256))
    error_message = "The reviewed artifact digest must be lowercase SHA-256."
  }
}

variable "artifact_byte_count" {
  type = number

  validation {
    condition     = var.artifact_byte_count == floor(var.artifact_byte_count) && var.artifact_byte_count >= 1 && var.artifact_byte_count <= 65536
    error_message = "The reviewed UTF-8 byte count must be an integer in 1..65536."
  }
}

provider "auth0" {
  domain              = "gmi-offline.invalid"
  debug               = false
  cli_login           = false
  dynamic_credentials = false
}

module "post_login_action" {
  source = "../modules/post_login_action"

  profile             = var.profile
  artifact_path       = var.artifact_path
  artifact_sha256     = var.artifact_sha256
  artifact_byte_count = var.artifact_byte_count
}

output "reviewed_artifact_sha256" {
  value = module.post_login_action.reviewed_artifact_sha256
}

output "reviewed_artifact_byte_count" {
  value = module.post_login_action.reviewed_artifact_byte_count
}

output "draft_contract" {
  value = module.post_login_action.draft_contract
}
