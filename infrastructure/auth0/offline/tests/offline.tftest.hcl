mock_provider "auth0" {
  alias           = "offline"
  override_during = plan

  mock_resource "auth0_action" {
    defaults = {
      id = "gmi-synthetic-action"
    }
  }
}

run "reviewed_draft" {
  command = plan
  providers = {
    auth0 = auth0.offline
  }

  assert {
    condition     = output.reviewed_artifact_sha256 == var.artifact_sha256
    error_message = "The actual resource code must match the complete artifact digest."
  }
  assert {
    condition     = output.reviewed_artifact_byte_count == var.artifact_byte_count
    error_message = "The actual resource code must preserve the complete UTF-8 bytes."
  }
  assert {
    condition = (
      output.draft_contract.name == "GMI offline contract" &&
      output.draft_contract.runtime == "node22" &&
      output.draft_contract.trigger.id == "post-login" &&
      output.draft_contract.trigger.version == "v3" &&
      output.draft_contract.deploy == false
    )
    error_message = "The actual resource must remain the exact draft-only Action."
  }
}

run "wrong_mode" {
  command = plan
  providers = {
    auth0 = auth0.offline
  }
  variables {
    execution_mode = "live"
  }
  expect_failures = [var.execution_mode]
}

run "invalid_count" {
  command = plan
  providers = {
    auth0 = auth0.offline
  }
  variables {
    artifact_byte_count = 0
  }
  expect_failures = [var.artifact_byte_count]
}

run "wrong_digest" {
  command = plan
  providers = {
    auth0 = auth0.offline
  }
  module {
    source = "../modules/post_login_action"
  }
  variables {
    artifact_sha256 = "0000000000000000000000000000000000000000000000000000000000000000"
  }
  expect_failures = [auth0_action.post_login]
}

run "wrong_count" {
  command = plan
  providers = {
    auth0 = auth0.offline
  }
  module {
    source = "../modules/post_login_action"
  }
  variables {
    artifact_byte_count = 1
  }
  expect_failures = [auth0_action.post_login]
}

run "invalid_profile" {
  command = plan
  providers = {
    auth0 = auth0.offline
  }
  module {
    source = "../modules/post_login_action"
  }
  variables {
    profile = {
      client_identity        = "gmi-offline-client"
      connection_id          = "con_gmi_offline"
      connection_name        = "-invalid"
      attestation_claim_name = "https://gmi.example/claims/auth0-session-attestation"
    }
  }
  expect_failures = [var.profile]
}
