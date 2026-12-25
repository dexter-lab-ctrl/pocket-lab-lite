---
title: "SQLite knowledgebase"
description: "Semantic SQLite metadata linked to SchemaSpy and API consumers."
generated: true
audience: knowledgebase
confidence: generated
source_commit: uncommitted
generated_at: uncommitted
generator: scripts/docs/knowledge/generate_knowledge.py
generator_version: 3
---

# SQLite knowledgebase

SchemaSpy remains the structural authority; this page adds semantic ownership.

## `app_action_lifecycle`

Source-derived apps persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | apps |
| Owner | not a prepared projection |
| Writer | App Catalog lifecycle and action services |
| Readers | /api/lite/catalog, /api/lite/apps/{app_id}/actions |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_phase3c_app_actions_status_latest, idx_app_actions_active, idx_app_actions_history, sqlite_autoindex_app_action_lifecycle_1 |
| Confidence | inferred |

## `app_credential_metadata`

Source-derived apps persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | apps |
| Owner | not a prepared projection |
| Writer | App Catalog lifecycle and action services |
| Readers | /api/lite/catalog, /api/lite/apps/{app_id}/actions |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_app_credential_status, sqlite_autoindex_app_credential_metadata_1 |
| Confidence | inferred |

## `app_current_state`

Source-derived apps persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | apps |
| Owner | apps |
| Writer | App Catalog lifecycle and action services |
| Readers | /api/lite/catalog, /api/lite/apps/{app_id}/actions |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_app_current_updated, idx_app_current_order, sqlite_autoindex_app_current_state_1 |
| Confidence | inferred |

## `assurance_execution_checkpoints`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_assurance_checkpoints_run_status, sqlite_autoindex_assurance_execution_checkpoints_1 |
| Confidence | inferred |

## `assurance_findings`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_assurance_findings_scenario, idx_assurance_findings_stable_key, idx_assurance_findings_run_severity, sqlite_autoindex_assurance_findings_1 |
| Confidence | inferred |

## `assurance_runs`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_assurance_runs_active_admission, idx_assurance_runs_lease, idx_assurance_runs_history, idx_assurance_one_active, sqlite_autoindex_assurance_runs_1 |
| Confidence | inferred |

## `assurance_scenarios`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_assurance_scenarios_status, sqlite_autoindex_assurance_scenarios_1 |
| Confidence | inferred |

## `assurance_tool_results`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_assurance_tool_results_run, sqlite_autoindex_assurance_tool_results_1 |
| Confidence | inferred |

## `audit_evidence_index`

Source-derived audit persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | audit |
| Owner | audit |
| Writer | audit evidence indexing services |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_phase3c_audit_latest, idx_audit_operation_created, idx_audit_entity_created, sqlite_autoindex_audit_evidence_index_1 |
| Confidence | inferred |

## `auth_session_assurance`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_auth_session_assurance_current, sqlite_autoindex_auth_session_assurance_1 |
| Confidence | inferred |

## `auth_sessions`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_auth_sessions_human_active, sqlite_autoindex_auth_sessions_2, sqlite_autoindex_auth_sessions_1 |
| Confidence | inferred |

## `backup_manifest_index`

Source-derived recovery persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | recovery |
| Owner | recovery |
| Writer | Recovery services and worker completion handlers |
| Readers | /api/lite/recovery, /api/lite/recovery/details |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_backup_manifest_created, sqlite_autoindex_backup_manifest_index_1 |
| Confidence | inferred |

## `command_lifecycle`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_commands_nonterminal_age, idx_commands_attention_latest, idx_commands_lifecycle_stage, idx_commands_entity_history, idx_commands_status_updated, idx_commands_entity_active_latest, idx_commands_entity_active, sqlite_autoindex_command_lifecycle_1 |
| Confidence | inferred |

## `device_awareness_state`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | devices |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_device_awareness_identity, idx_device_awareness_removal, idx_device_awareness_staleness, sqlite_autoindex_device_awareness_state_1 |
| Confidence | inferred |

## `device_current_state`

Durable current enrolled-device projection

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | fleet |
| Writer | fleet/device projection writer |
| Readers | GET /api/lite/fleet |
| Retention | until explicit retirement |
| Classification | restricted operational metadata |
| Indexes | idx_device_current_stale_order, idx_device_current_stale, idx_device_current_fleet_order, sqlite_autoindex_device_current_state_1 |
| Confidence | source-derived |

## `device_enrollment_registry`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_device_enrollment_generation, idx_device_enrollment_last_seen, idx_device_enrollment_name, idx_device_enrollment_active_order, sqlite_autoindex_device_enrollment_registry_1 |
| Confidence | inferred |

## `device_health_attention`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_device_health_attention_active_time, idx_device_health_attention_device_status, idx_device_health_attention_active_reason, sqlite_autoindex_device_health_attention_1 |
| Confidence | inferred |

## `device_health_current`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | devices |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_device_health_attention, idx_device_health_status, sqlite_autoindex_device_health_current_1 |
| Confidence | inferred |

## `device_health_transitions`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_device_health_transitions_device_time, sqlite_autoindex_device_health_transitions_1 |
| Confidence | inferred |

## `device_heartbeats`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_device_heartbeats_stale, idx_device_heartbeats_latest, sqlite_autoindex_device_heartbeats_1 |
| Confidence | inferred |

## `device_identity_guards`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_device_identity_guards_1 |
| Confidence | inferred |

## `device_invite_lifecycle`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_device_invites_status, idx_device_invites_active_latest, idx_device_invites_identity, sqlite_autoindex_device_invite_lifecycle_1 |
| Confidence | inferred |

## `device_lifecycle_events`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_device_lifecycle_generation, idx_device_lifecycle_events_dedupe, idx_device_lifecycle_type_time, idx_device_lifecycle_device_time, sqlite_autoindex_device_lifecycle_events_1 |
| Confidence | inferred |

## `device_lifecycle_transactions`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_device_lifecycle_transactions_export, idx_device_lifecycle_transactions_device, sqlite_autoindex_device_lifecycle_transactions_3, sqlite_autoindex_device_lifecycle_transactions_2, sqlite_autoindex_device_lifecycle_transactions_1 |
| Confidence | inferred |

## `device_recovery_history`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_device_recovery_history, sqlite_autoindex_device_recovery_history_1 |
| Confidence | inferred |

## `device_removal_receipts`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_device_removal_receipts_device_time, sqlite_autoindex_device_removal_receipts_1 |
| Confidence | inferred |

## `device_role_assignments`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_device_role_assignments_active, idx_device_role_assignments_desired, sqlite_autoindex_device_role_assignments_1 |
| Confidence | inferred |

## `device_role_change_operations`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_device_role_change_device, idx_device_role_change_status, sqlite_autoindex_device_role_change_operations_2, sqlite_autoindex_device_role_change_operations_1 |
| Confidence | inferred |

## `device_supervisor_state`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | devices |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_device_supervisor_freshness, sqlite_autoindex_device_supervisor_state_1 |
| Confidence | inferred |

## `device_system_profiles`

Source-derived devices persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | devices |
| Owner | not a prepared projection |
| Writer | device lifecycle and projection services |
| Readers | /api/lite/fleet, /api/lite/devices/{device_id} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_device_system_profiles_updated, sqlite_autoindex_device_system_profiles_1 |
| Confidence | inferred |

## `domain_revisions`

Source-derived projections persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | projections |
| Owner | projections |
| Writer | prepared projection scheduler |
| Readers | /api/lite/diagnostics/runtime, /api/lite/revisions |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_domain_revisions_1 |
| Confidence | inferred |

## `enterprise_configuration`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `enterprise_memberships`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_enterprise_memberships_active_role, sqlite_autoindex_enterprise_memberships_1 |
| Confidence | inferred |

## `harness_audit_events`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_harness_audit_target_device, idx_harness_audit_events_session, idx_harness_audit_events_time |
| Confidence | inferred |

## `harness_challenges`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_harness_challenges_expiry, sqlite_autoindex_harness_challenges_2, sqlite_autoindex_harness_challenges_1 |
| Confidence | inferred |

## `harness_recovery_receipts`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_harness_recovery_receipts_binding, idx_harness_recovery_receipts_status, sqlite_autoindex_harness_recovery_receipts_2, sqlite_autoindex_harness_recovery_receipts_1 |
| Confidence | inferred |

## `harness_sessions`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_harness_sessions_target_device, idx_harness_sessions_status, sqlite_autoindex_harness_sessions_2, sqlite_autoindex_harness_sessions_1 |
| Confidence | inferred |

## `human_credentials`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_human_credentials_active_password, sqlite_autoindex_human_credentials_1 |
| Confidence | inferred |

## `human_enrollment_claims`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_human_enrollment_claim_expiry, idx_human_enrollment_claim_human, idx_human_enrollment_claim_hash, sqlite_autoindex_human_enrollment_claims_2, sqlite_autoindex_human_enrollment_claims_1 |
| Confidence | inferred |

## `human_identities`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_human_identities_2, sqlite_autoindex_human_identities_1 |
| Confidence | inferred |

## `identity_audit_events`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_identity_audit_recent |
| Confidence | inferred |

## `lite_home_activity_read_cursors`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_lite_home_activity_read_cursors_1 |
| Confidence | inferred |

## `lite_installed_release_identity`

Source-derived release persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | release |
| Owner | not a prepared projection |
| Writer | release runtime and identity services |
| Readers | /api/lite/release |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_lite_installed_release_identity_mode, sqlite_autoindex_lite_installed_release_identity_1 |
| Confidence | inferred |

## `lite_lifecycle_audit`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_lifecycle_audit_decision, sqlite_autoindex_lite_lifecycle_audit_1 |
| Confidence | inferred |

## `lite_lifecycle_boundary_scopes`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_lite_lifecycle_boundary_scopes_1 |
| Confidence | inferred |

## `lite_lifecycle_candidate_consent`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_lifecycle_candidate_consent_history, idx_lifecycle_candidate_consent_current, sqlite_autoindex_lite_lifecycle_candidate_consent_1 |
| Confidence | inferred |

## `lite_lifecycle_capability_activation`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | lite_lifecycle_capability_activation_history, lite_lifecycle_capability_activation_current, sqlite_autoindex_lite_lifecycle_capability_activation_1 |
| Confidence | inferred |

## `lite_lifecycle_grants`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_lifecycle_grants_purpose, idx_lite_lifecycle_grants_current, sqlite_autoindex_lite_lifecycle_grants_2, sqlite_autoindex_lite_lifecycle_grants_1 |
| Confidence | inferred |

## `lite_lifecycle_policy_execution`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_lifecycle_policy_execution_owner, sqlite_autoindex_lite_lifecycle_policy_execution_2, sqlite_autoindex_lite_lifecycle_policy_execution_1 |
| Confidence | inferred |

## `lite_lifecycle_preferences`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_lifecycle_release_execution`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | lite_lifecycle_release_execution_history, lite_lifecycle_release_execution_single_flight, sqlite_autoindex_lite_lifecycle_release_execution_1 |
| Confidence | inferred |

## `lite_lifecycle_service_delegations`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_lifecycle_delegation_purpose, sqlite_autoindex_lite_lifecycle_service_delegations_2, sqlite_autoindex_lite_lifecycle_service_delegations_1 |
| Confidence | inferred |

## `lite_lifecycle_workspace`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_lite_lifecycle_workspace_1 |
| Confidence | inferred |

## `lite_release_trust_configuration`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_release_trust_floor`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_release_trust_observation`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_release_trust_pin`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_release_trust_receipts`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_lite_release_trust_receipts_2, sqlite_autoindex_lite_release_trust_receipts_1 |
| Confidence | inferred |

## `lite_release_trust_transitions`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_release_trusted_time`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_revision_events`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | control_plane |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_lite_revision_events_retention, idx_lite_revision_events_replay, idx_lite_revision_events_domain_revision |
| Confidence | inferred |

## `lite_runtime_identity_projection`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | control_plane |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_system_health_activation_fence`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_system_health_automation_attempts`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | lite_system_health_auto_recent, lite_system_health_auto_singleflight, sqlite_autoindex_lite_system_health_automation_attempts_1 |
| Confidence | inferred |

## `lite_system_health_automation_policy`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_system_health_availability_samples`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | lite_system_health_availability_service, sqlite_autoindex_lite_system_health_availability_samples_1 |
| Confidence | inferred |

## `lite_system_health_control_audit`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | lite_system_health_control_audit_recent |
| Confidence | inferred |

## `lite_system_health_diagnoses`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | lite_system_health_diagnoses_incident, sqlite_autoindex_lite_system_health_diagnoses_1 |
| Confidence | inferred |

## `lite_system_health_events`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | lite_system_health_events_recent |
| Confidence | inferred |

## `lite_system_health_host_protection`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_system_health_incidents`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_lite_system_health_incident_generation, lite_system_health_incidents_target, lite_system_health_incidents_current, sqlite_autoindex_lite_system_health_incidents_1 |
| Confidence | inferred |

## `lite_system_health_maintenance_admissions`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | lite_system_health_maintenance_recent, lite_system_health_maintenance_singleflight, sqlite_autoindex_lite_system_health_maintenance_admissions_2, sqlite_autoindex_lite_system_health_maintenance_admissions_1 |
| Confidence | inferred |

## `lite_system_health_maintenance_resolutions`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | sqlite_autoindex_lite_system_health_maintenance_resolutions_1 |
| Confidence | inferred |

## `lite_system_health_observations`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_lite_system_health_observation_generation, sqlite_autoindex_lite_system_health_observations_1 |
| Confidence | inferred |

## `lite_system_health_owner_recovery_evidence`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | lite_system_health_owner_recovery_pending, lite_system_health_owner_recovery_recent, sqlite_autoindex_lite_system_health_owner_recovery_evidence_2, sqlite_autoindex_lite_system_health_owner_recovery_evidence_1 |
| Confidence | inferred |

## `lite_system_health_preferences`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `lite_system_health_recovery_requests`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | lite_system_health_recovery_single_flight, lite_system_health_recovery_actor, lite_system_health_recovery_incident, lite_system_health_recovery_ready, sqlite_autoindex_lite_system_health_recovery_requests_2, sqlite_autoindex_lite_system_health_recovery_requests_1 |
| Confidence | inferred |

## `lite_system_health_repair_attempts`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | lite_system_health_repairs_incident, sqlite_autoindex_lite_system_health_repair_attempts_2, sqlite_autoindex_lite_system_health_repair_attempts_1 |
| Confidence | inferred |

## `lite_system_health_repair_denials`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | lite_system_health_denials_recent, sqlite_autoindex_lite_system_health_repair_denials_2, sqlite_autoindex_lite_system_health_repair_denials_1 |
| Confidence | inferred |

## `lite_system_health_request_authority`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_lite_system_health_request_authority_1 |
| Confidence | inferred |

## `lite_system_health_service_owner_evidence`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | lite_system_health_service_owner_recent, lite_system_health_service_owner_pending, sqlite_autoindex_lite_system_health_service_owner_evidence_1 |
| Confidence | inferred |

## `owner_approved_operations`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_owner_approved_operations_requester, idx_owner_approved_operations_lifecycle, sqlite_autoindex_owner_approved_operations_2, sqlite_autoindex_owner_approved_operations_1 |
| Confidence | inferred |

## `owner_claims`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_owner_claims_active, sqlite_autoindex_owner_claims_3, sqlite_autoindex_owner_claims_2, sqlite_autoindex_owner_claims_1 |
| Confidence | inferred |

## `owner_operation_challenges`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_owner_operation_challenges_expiry, sqlite_autoindex_owner_operation_challenges_2, sqlite_autoindex_owner_operation_challenges_1 |
| Confidence | inferred |

## `owner_operation_client_pairing_events`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_owner_operation_client_pairing_events_pairing |
| Confidence | inferred |

## `owner_operation_client_pairings`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_owner_operation_client_pairings_active_key, idx_owner_operation_client_pairings_client, idx_owner_operation_client_pairings_lifecycle, sqlite_autoindex_owner_operation_client_pairings_1 |
| Confidence | inferred |

## `owner_operation_clients`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_owner_operation_clients_status, sqlite_autoindex_owner_operation_clients_2, sqlite_autoindex_owner_operation_clients_1 |
| Confidence | inferred |

## `owner_operation_events`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_owner_operation_events_operation |
| Confidence | inferred |

## `phase3b_current_state`

Source-derived prepared state persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | prepared_state |
| Owner | prepared_state |
| Writer | prepared state projection services |
| Readers | /api/lite/status |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_phase3b_current_state_revision, idx_phase3b_current_state_status, sqlite_autoindex_phase3b_current_state_1 |
| Confidence | inferred |

## `phase3b_revision_events`

Source-derived prepared state persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | prepared_state |
| Owner | prepared_state |
| Writer | prepared state projection services |
| Readers | /api/lite/status |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_phase3b_revision_events_domain_recent, idx_phase3b_revision_events_retention, idx_phase3b_revision_events_replay, sqlite_autoindex_phase3b_revision_events_1 |
| Confidence | inferred |

## `policy_activation_operations`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_policy_activation_single_nonterminal, idx_policy_activation_operations_state, sqlite_autoindex_policy_activation_operations_1 |
| Confidence | inferred |

## `policy_approvals`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_policy_approvals_scope, idx_policy_approvals_pending, sqlite_autoindex_policy_approvals_2, sqlite_autoindex_policy_approvals_1 |
| Confidence | inferred |

## `policy_continuation_events`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_policy_continuation_events_subject |
| Confidence | inferred |

## `policy_decision_details`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | sqlite_autoindex_policy_decision_details_1 |
| Confidence | inferred |

## `policy_decisions`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_policy_decisions_action, idx_policy_decisions_recent, sqlite_autoindex_policy_decisions_1 |
| Confidence | inferred |

## `policy_recovery_resolutions`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_policy_recovery_resolutions_operation, sqlite_autoindex_policy_recovery_resolutions_2, sqlite_autoindex_policy_recovery_resolutions_1 |
| Confidence | inferred |

## `policy_revisions`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | control_plane |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_policy_revisions_lifecycle, sqlite_autoindex_policy_revisions_2, sqlite_autoindex_policy_revisions_1 |
| Confidence | inferred |

## `policy_runtime_state`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | control_plane |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `policy_temporary_exceptions`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_policy_exceptions_scope, sqlite_autoindex_policy_temporary_exceptions_1 |
| Confidence | inferred |

## `projection_dirty_signals`

Source-derived projections persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | projections |
| Owner | projections |
| Writer | prepared projection scheduler |
| Readers | /api/lite/diagnostics/runtime, /api/lite/revisions |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_projection_dirty_signals_pending, sqlite_autoindex_projection_dirty_signals_1 |
| Confidence | inferred |

## `projection_refresh_state`

Bounded projection scheduler state

| Field | Value |
| --- | --- |
| Domain | projections |
| Owner | projection scheduler |
| Writer | projection scheduler |
| Readers | diagnostics endpoints |
| Retention | current state |
| Classification | internal metadata |
| Indexes | idx_projection_refresh_ready, sqlite_autoindex_projection_refresh_state_1 |
| Confidence | source-derived |

## `qli_authority_operations`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | qli_authority_operations_run, sqlite_autoindex_qli_authority_operations_1 |
| Confidence | inferred |

## `qli_qualification_runs`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | qli_qualification_runs_active, qli_qualification_runs_candidate_policy, sqlite_autoindex_qli_qualification_runs_1 |
| Confidence | inferred |

## `qli_stage_attempts`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | qli_stage_attempts_single_active, sqlite_autoindex_qli_stage_attempts_1 |
| Confidence | inferred |

## `recovery_backup_location_events`

Source-derived recovery persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | recovery |
| Owner | not a prepared projection |
| Writer | Recovery services and worker completion handlers |
| Readers | /api/lite/recovery, /api/lite/recovery/details |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_recovery_backup_location_events_location, idx_recovery_backup_location_events_time |
| Confidence | inferred |

## `recovery_backup_locations`

Source-derived recovery persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | recovery |
| Owner | not a prepared projection |
| Writer | Recovery services and worker completion handlers |
| Readers | /api/lite/recovery, /api/lite/recovery/details |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_recovery_backup_locations_selected, idx_recovery_backup_locations_default, sqlite_autoindex_recovery_backup_locations_1 |
| Confidence | inferred |

## `recovery_code_batches`

Source-derived recovery persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | recovery |
| Owner | not a prepared projection |
| Writer | Recovery services and worker completion handlers |
| Readers | /api/lite/recovery, /api/lite/recovery/details |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_recovery_code_batch_generation, sqlite_autoindex_recovery_code_batches_1 |
| Confidence | inferred |

## `recovery_codes`

Source-derived recovery persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | recovery |
| Owner | not a prepared projection |
| Writer | Recovery services and worker completion handlers |
| Readers | /api/lite/recovery, /api/lite/recovery/details |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_recovery_codes_batch_active, sqlite_autoindex_recovery_codes_2, sqlite_autoindex_recovery_codes_1 |
| Confidence | inferred |

## `recovery_current_state`

Source-derived recovery persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | recovery |
| Owner | recovery |
| Writer | Recovery services and worker completion handlers |
| Readers | /api/lite/recovery, /api/lite/recovery/details |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `recovery_operations`

Source-derived recovery persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | recovery |
| Owner | not a prepared projection |
| Writer | Recovery services and worker completion handlers |
| Readers | /api/lite/recovery, /api/lite/recovery/details |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_phase3c_recovery_status_latest, idx_recovery_operations_updated, idx_recovery_operations_history, sqlite_autoindex_recovery_operations_1 |
| Confidence | inferred |

## `release_runtime_projection`

Source-derived release persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | release |
| Owner | release |
| Writer | release runtime and identity services |
| Readers | /api/lite/release |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_release_runtime_active_lease, idx_release_runtime_status_updated, sqlite_autoindex_release_runtime_projection_1 |
| Confidence | inferred |

## `schema_migrations`

Source-derived database persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | database |
| Owner | not a prepared projection |
| Writer | SQLite migration runner |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | — |
| Confidence | inferred |

## `security_database_backups`

Source-derived security persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | not a prepared projection |
| Writer | Security store and scanner completion services |
| Readers | /api/lite/security/summary, /api/lite/security/profiles/{profile} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_security_database_backups_created, sqlite_autoindex_security_database_backups_1 |
| Confidence | inferred |

## `security_database_restores`

Source-derived security persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | not a prepared projection |
| Writer | Security store and scanner completion services |
| Readers | /api/lite/security/summary, /api/lite/security/profiles/{profile} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_security_database_restores_requested, sqlite_autoindex_security_database_restores_1 |
| Confidence | inferred |

## `security_maintenance_runs`

Source-derived security persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | not a prepared projection |
| Writer | Security store and scanner completion services |
| Readers | /api/lite/security/summary, /api/lite/security/profiles/{profile} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_phase3c_maintenance_status_latest, idx_security_maintenance_kind_requested, sqlite_autoindex_security_maintenance_runs_1 |
| Confidence | inferred |

## `security_profile_snapshots`

Source-derived security persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | security |
| Writer | Security store and scanner completion services |
| Readers | /api/lite/security/summary, /api/lite/security/profiles/{profile} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | sqlite_autoindex_security_profile_snapshots_1 |
| Confidence | inferred |

## `security_scan_evidence_refs`

Source-derived security persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | not a prepared projection |
| Writer | Security store and scanner completion services |
| Readers | /api/lite/security/summary, /api/lite/security/profiles/{profile} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_security_evidence_run_kind, sqlite_autoindex_security_scan_evidence_refs_1 |
| Confidence | inferred |

## `security_scan_findings`

Source-derived security persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | not a prepared projection |
| Writer | Security store and scanner completion services |
| Readers | /api/lite/security/summary, /api/lite/security/profiles/{profile} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_security_findings_fingerprint, idx_security_findings_run_severity, sqlite_autoindex_security_scan_findings_1 |
| Confidence | inferred |

## `security_scan_progress_events`

Source-derived security persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | not a prepared projection |
| Writer | Security store and scanner completion services |
| Readers | /api/lite/security/summary, /api/lite/security/profiles/{profile} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_security_progress_created, idx_security_progress_run_event, sqlite_autoindex_security_scan_progress_events_2, sqlite_autoindex_security_scan_progress_events_1 |
| Confidence | inferred |

## `security_scan_runs`

Canonical Security scan lifecycle

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | security |
| Writer | Security API/worker store |
| Readers | Security summary/profile/progress endpoints |
| Retention | bounded by Security retention policy |
| Classification | sanitized operational metadata |
| Indexes | idx_security_runs_app_updated_latest, idx_security_runs_profile_updated_latest, idx_security_runs_profile_history_cursor, idx_security_runs_history_cursor, idx_security_runs_progress_latest, idx_security_runs_delivery_state, idx_security_runs_status_updated, idx_security_runs_profile_completed, sqlite_autoindex_security_scan_runs_2, sqlite_autoindex_security_scan_runs_1 |
| Confidence | source-derived |

## `security_scan_tool_runs`

Source-derived security persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | not a prepared projection |
| Writer | Security store and scanner completion services |
| Readers | /api/lite/security/summary, /api/lite/security/profiles/{profile} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_security_tool_runs_run, sqlite_autoindex_security_scan_tool_runs_1 |
| Confidence | inferred |

## `security_store_metadata`

Source-derived security persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | security |
| Owner | not a prepared projection |
| Writer | Security store and scanner completion services |
| Readers | /api/lite/security/summary, /api/lite/security/profiles/{profile} |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_security_store_metadata_1 |
| Confidence | inferred |

## `synthetic_principals`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_synthetic_principals_target_device, idx_synthetic_principals_status, sqlite_autoindex_synthetic_principals_2, sqlite_autoindex_synthetic_principals_1 |
| Confidence | inferred |

## `webauthn_challenges`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_webauthn_challenges_expiry, sqlite_autoindex_webauthn_challenges_2, sqlite_autoindex_webauthn_challenges_1 |
| Confidence | inferred |

## `webauthn_credentials`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_webauthn_credentials_human_active, sqlite_autoindex_webauthn_credentials_1 |
| Confidence | inferred |

## `webauthn_users`

Source-derived control plane persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | control_plane |
| Owner | not a prepared projection |
| Writer | source-defined control-plane service |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | sqlite_autoindex_webauthn_users_2, sqlite_autoindex_webauthn_users_1 |
| Confidence | inferred |

## `workflow_command_state`

Source-derived workflow persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | workflow |
| Owner | workflow |
| Writer | workflow projection services |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_workflow_command_workflow, sqlite_autoindex_workflow_command_state_1 |
| Confidence | inferred |

## `workflow_current_state`

Source-derived workflow persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | workflow |
| Owner | workflow |
| Writer | workflow projection services |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | restricted operational metadata |
| Indexes | idx_workflow_current_terminal_updated, idx_workflow_current_status_updated, sqlite_autoindex_workflow_current_state_1 |
| Confidence | inferred |

## `workflow_event_index`

Source-derived workflow persistence object; detailed ownership is conservatively inferred from its migration-defined name.

| Field | Value |
| --- | --- |
| Domain | workflow |
| Owner | workflow |
| Writer | workflow projection services |
| Readers | — |
| Retention | domain-owned bounded retention or explicit lifecycle policy; verify the owning service before destructive maintenance |
| Classification | internal operational metadata |
| Indexes | idx_workflow_event_workflow_time, sqlite_autoindex_workflow_event_index_1 |
| Confidence | inferred |
