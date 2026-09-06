terraform {
  required_version = "= 1.15.9"

  required_providers {
    auth0 = {
      source  = "auth0/auth0"
      version = "= 1.56.0"
    }
  }
}

variable "profile" {
  type = object({
    client_identity        = string
    connection_id          = string
    connection_name        = string
    attestation_claim_name = string
  })

  validation {
    condition = (
      length(var.profile.client_identity) >= 1 &&
      length(var.profile.client_identity) <= 255 &&
      trimspace(var.profile.client_identity) == var.profile.client_identity &&
      can(regex("^[!-~]{1,128}$", var.profile.connection_id)) &&
      can(regex("^([A-Za-z0-9]|[A-Za-z0-9][A-Za-z0-9-]{0,33}[A-Za-z0-9])$", var.profile.connection_name)) &&
      can(regex("^https://[^/?#]+/claims/auth0-session-attestation$", var.profile.attestation_claim_name))
    )
    error_message = "Profile fields must satisfy the bounded lexical shape; G17U remains the policy owner."
  }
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

locals {
  artifact_base64 = base64encode(file(var.artifact_path))
  artifact_bytes = length(local.artifact_base64) / 4 * 3 - (
    endswith(local.artifact_base64, "==") ? 2 : endswith(local.artifact_base64, "=") ? 1 : 0
  )
}

resource "auth0_action" "post_login" {
  name    = "GMI offline contract"
  runtime = "node22"
  code    = file(var.artifact_path)
  deploy  = false

  supported_triggers {
    id      = "post-login"
    version = "v3"
  }

  lifecycle {
    precondition {
      condition     = filesha256(var.artifact_path) == var.artifact_sha256
      error_message = "The complete reviewed artifact digest must match."
    }
    precondition {
      condition     = local.artifact_bytes == var.artifact_byte_count
      error_message = "The complete reviewed UTF-8 byte count must match."
    }
  }
}

output "reviewed_artifact_sha256" {
  value = sha256(auth0_action.post_login.code)
}

output "reviewed_artifact_byte_count" {
  value = length(base64encode(auth0_action.post_login.code)) / 4 * 3 - (
    endswith(base64encode(auth0_action.post_login.code), "==") ? 2 : endswith(base64encode(auth0_action.post_login.code), "=") ? 1 : 0
  )
}

output "draft_contract" {
  value = {
    name    = auth0_action.post_login.name
    runtime = auth0_action.post_login.runtime
    trigger = {
      id      = one(auth0_action.post_login.supported_triggers).id
      version = one(auth0_action.post_login.supported_triggers).version
    }
    deploy = auth0_action.post_login.deploy
  }
}
