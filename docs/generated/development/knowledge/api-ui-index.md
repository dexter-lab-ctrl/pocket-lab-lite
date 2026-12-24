---
title: "API ↔ UI reverse index"
description: "Cross-reference from FastAPI contracts to frontend consumers and back."
generated: true
audience: knowledgebase
confidence: generated
source_commit: uncommitted
generated_at: uncommitted
generator: scripts/docs/knowledge/generate_knowledge.py
generator_version: 3
---

# API ↔ UI reverse index

## API → UI

| API | Domain | UI consumers | Operation | Confidence |
| --- | --- | --- | --- | --- |
| `DELETE /api/lite/apps/photoprism/storage-mappings/{mapping_id}` | apps | — | delete_photoprism_storage_mapping_api_lite_apps_photoprism_storage_mappings__mapping_id__delete | contract-derived |
| `DELETE /api/lite/enterprise/identity/people/{human_id}` | enterprise | — | remove_enterprise_person_api_lite_enterprise_identity_people__human_id__delete | contract-derived |
| `DELETE /api/lite/harness/principals/{principal_id}` | harness | — | revoke_principal_api_lite_harness_principals__principal_id__delete | contract-derived |
| `DELETE /api/lite/harness/session/{session_id}` | harness | — | revoke_session_api_lite_harness_session__session_id__delete | contract-derived |
| `DELETE /api/lite/identity/passkeys/{credential_id}` | identity | — | revoke_lite_passkey_api_lite_identity_passkeys__credential_id__delete | contract-derived |
| `DELETE /api/lite/identity/sessions/{session_id}` | identity | — | revoke_lite_identity_session_api_lite_identity_sessions__session_id__delete | contract-derived |
| `GET /api/lite/apps/lifecycle` | apps | — | get_lite_app_lifecycle_profiles_api_lite_apps_lifecycle_get | contract-derived |
| `GET /api/lite/apps/lifecycle/{app_id}` | apps | — | get_lite_app_lifecycle_profile_api_lite_apps_lifecycle__app_id__get | contract-derived |
| `GET /api/lite/apps/photoprism/storage-mappings` | apps | — | get_photoprism_storage_mappings_api_lite_apps_photoprism_storage_mappings_get | contract-derived |
| `GET /api/lite/apps/photoprism/storage-preview` | apps | — | get_photoprism_storage_preview_api_lite_apps_photoprism_storage_preview_get | contract-derived |
| `GET /api/lite/apps/{app_id}/action-history` | apps | — | get_lite_app_action_history_api_lite_apps__app_id__action_history_get | contract-derived |
| `GET /api/lite/apps/{app_id}/actions` | apps | LiteApp | get_lite_app_actions_api_lite_apps__app_id__actions_get | contract-derived |
| `GET /api/lite/apps/{app_id}/backup` | apps | — | get_lite_app_backup_status_api_lite_apps__app_id__backup_get | contract-derived |
| `GET /api/lite/apps/{app_id}/backups` | apps | — | list_lite_app_backups_api_lite_apps__app_id__backups_get | contract-derived |
| `GET /api/lite/apps/{app_id}/backups/{backup_id}/receipt` | apps | — | get_lite_app_backup_receipt_api_lite_apps__app_id__backups__backup_id__receipt_get | contract-derived |
| `GET /api/lite/apps/{app_id}/credentials` | apps | — | get_lite_app_credentials_api_lite_apps__app_id__credentials_get | contract-derived |
| `GET /api/lite/apps/{app_id}/evidence` | apps | — | get_lite_app_evidence_api_lite_apps__app_id__evidence_get | contract-derived |
| `GET /api/lite/apps/{app_id}/recovery` | apps | — | get_lite_app_recovery_contract_api_lite_apps__app_id__recovery_get | contract-derived |
| `GET /api/lite/apps/{app_id}/resource` | apps | — | get_lite_app_resource_api_lite_apps__app_id__resource_get | contract-derived |
| `GET /api/lite/apps/{app_id}/restore/previews/{preview_id}` | apps | — | get_lite_app_restore_preview_api_lite_apps__app_id__restore_previews__preview_id__get | contract-derived |
| `GET /api/lite/apps/{app_id}/update` | apps | — | get_lite_app_update_status_api_lite_apps__app_id__update_get | contract-derived |
| `GET /api/lite/apps/{app_id}/update/receipts/{operation_id}` | apps | — | get_lite_app_update_receipt_api_lite_apps__app_id__update_receipts__operation_id__get | contract-derived |
| `GET /api/lite/catalog` | apps | LiteApp | get_lite_catalog_api_lite_catalog_get | contract-derived |
| `GET /api/lite/commands/history` | commands | — | get_lite_command_history_api_lite_commands_history_get | contract-derived |
| `GET /api/lite/devices/{device_id}` | devices | — | get_lite_device_details_api_lite_devices__device_id__get | contract-derived |
| `GET /api/lite/devices/{device_id}/health` | devices | — | get_lite_device_health_api_lite_devices__device_id__health_get | contract-derived |
| `GET /api/lite/devices/{device_id}/health/history` | devices | — | get_lite_device_health_history_api_lite_devices__device_id__health_history_get | contract-derived |
| `GET /api/lite/devices/{device_id}/history` | devices | — | get_lite_device_lifecycle_history_api_lite_devices__device_id__history_get | contract-derived |
| `GET /api/lite/devices/{device_id}/removal-assessment` | devices | LiteDevices | get_lite_device_removal_assessment_api_lite_devices__device_id__removal_assessment_get | contract-derived |
| `GET /api/lite/devices/{node_id}/photo-backup` | devices | — | lite_photo_backup_device_status_api_lite_devices__node_id__photo_backup_get | contract-derived |
| `GET /api/lite/diagnostics/frontend-lifecycle/challenge` | diagnostics | — | get_frontend_lifecycle_diagnostics_challenge_api_lite_diagnostics_frontend_lifecycle_challenge_get | contract-derived |
| `GET /api/lite/diagnostics/runtime` | diagnostics | — | get_lite_runtime_diagnostics_api_lite_diagnostics_runtime_get | contract-derived |
| `GET /api/lite/diagnostics/runtime/full` | diagnostics | — | get_lite_runtime_diagnostics_full_api_lite_diagnostics_runtime_full_get | contract-derived |
| `GET /api/lite/enterprise/access` | enterprise | — | enterprise_access_api_lite_enterprise_access_get | contract-derived |
| `GET /api/lite/enterprise/identity` | enterprise | — | enterprise_identity_api_lite_enterprise_identity_get | contract-derived |
| `GET /api/lite/enterprise/identity/enrollment/status` | enterprise | — | legacy_person_claim_status_api_lite_enterprise_identity_enrollment_status_get | contract-derived |
| `GET /api/lite/enterprise/identity/members` | enterprise | — | enterprise_members_api_lite_enterprise_identity_members_get | contract-derived |
| `GET /api/lite/enterprise/identity/mode/preview` | enterprise | — | preview_enterprise_mode_api_lite_enterprise_identity_mode_preview_get | contract-derived |
| `GET /api/lite/enterprise/identity/people` | enterprise | — | enterprise_people_api_lite_enterprise_identity_people_get | contract-derived |
| `GET /api/lite/enterprise/identity/people/{human_id}` | enterprise | — | enterprise_person_api_lite_enterprise_identity_people__human_id__get | contract-derived |
| `GET /api/lite/enterprise/identity/self` | enterprise | — | enterprise_identity_self_api_lite_enterprise_identity_self_get | contract-derived |
| `GET /api/lite/enterprise/rules/activations/{operation_id}` | enterprise | — | operation_api_lite_enterprise_rules_activations__operation_id__get | contract-derived |
| `GET /api/lite/enterprise/rules/analysis` | enterprise | — | analysis_api_lite_enterprise_rules_analysis_get | contract-derived |
| `GET /api/lite/enterprise/rules/approvals` | enterprise | — | approvals_api_lite_enterprise_rules_approvals_get | contract-derived |
| `GET /api/lite/enterprise/rules/approvals/{approval_id}` | enterprise | — | approval_api_lite_enterprise_rules_approvals__approval_id__get | contract-derived |
| `GET /api/lite/enterprise/rules/decisions` | enterprise | — | decisions_api_lite_enterprise_rules_decisions_get | contract-derived |
| `GET /api/lite/enterprise/rules/decisions/{decision_id}` | enterprise | — | decision_api_lite_enterprise_rules_decisions__decision_id__get | contract-derived |
| `GET /api/lite/enterprise/rules/exceptions` | enterprise | — | exceptions_api_lite_enterprise_rules_exceptions_get | contract-derived |
| `GET /api/lite/enterprise/rules/health` | enterprise | — | health_api_lite_enterprise_rules_health_get | contract-derived |
| `GET /api/lite/enterprise/rules/revisions` | enterprise | — | revisions_api_lite_enterprise_rules_revisions_get | contract-derived |
| `GET /api/lite/enterprise/rules/revisions/{left_revision_id}/compare/{right_revision_id}` | enterprise | — | compare_api_lite_enterprise_rules_revisions__left_revision_id__compare__right_revision_id__get | contract-derived |
| `GET /api/lite/enterprise/rules/revisions/{revision_id}` | enterprise | — | revision_api_lite_enterprise_rules_revisions__revision_id__get | contract-derived |
| `GET /api/lite/enterprise/rules/source-sync/status` | enterprise | — | source_sync_status_api_lite_enterprise_rules_source_sync_status_get | contract-derived |
| `GET /api/lite/enterprise/rules/templates` | enterprise | — | templates_api_lite_enterprise_rules_templates_get | contract-derived |
| `GET /api/lite/events` | events | — | get_lite_revision_events_api_lite_events_get | contract-derived |
| `GET /api/lite/fleet` | devices | LiteDevices, LiteRulesEnterprise | get_lite_fleet_api_lite_fleet_get | contract-derived |
| `GET /api/lite/fleet/agent/bootstrap.sh` | devices | — | lite_fleet_agent_bootstrap_script_api_lite_fleet_agent_bootstrap_sh_get | contract-derived |
| `GET /api/lite/fleet/devices/{device_id}/recovery-history` | devices | — | get_lite_device_recovery_history_api_lite_fleet_devices__device_id__recovery_history_get | contract-derived |
| `GET /api/lite/fleet/devices/{device_id}/roles` | devices | — | get_lite_device_roles_api_lite_fleet_devices__device_id__roles_get | contract-derived |
| `GET /api/lite/fleet/devices/{node_id}/restart-agent/status` | devices | LiteDevices | lite_fleet_agent_restart_status_api_lite_fleet_devices__node_id__restart_agent_status_get | contract-derived |
| `GET /api/lite/fleet/health-summary` | devices | — | get_lite_fleet_health_summary_api_lite_fleet_health_summary_get | contract-derived |
| `GET /api/lite/fleet/invites/latest` | devices | — | get_latest_lite_fleet_invite_api_lite_fleet_invites_latest_get | contract-derived |
| `GET /api/lite/harness/capabilities` | harness | — | capabilities_api_lite_harness_capabilities_get | contract-derived |
| `GET /api/lite/harness/security-assurance/capabilities` | harness | — | capabilities_api_lite_harness_security_assurance_capabilities_get | contract-derived |
| `GET /api/lite/harness/security-assurance/faults` | harness | — | faults_api_lite_harness_security_assurance_faults_get | contract-derived |
| `GET /api/lite/harness/security-assurance/policy-sync/status` | harness | — | policy_sync_status_api_lite_harness_security_assurance_policy_sync_status_get | contract-derived |
| `GET /api/lite/harness/security-assurance/preflight` | harness | — | preflight_api_lite_harness_security_assurance_preflight_get | contract-derived |
| `GET /api/lite/harness/security-assurance/runs` | harness | — | runs_api_lite_harness_security_assurance_runs_get | contract-derived |
| `GET /api/lite/harness/security-assurance/runs/{run_id}` | harness | — | run_status_api_lite_harness_security_assurance_runs__run_id__get | contract-derived |
| `GET /api/lite/harness/security-assurance/runs/{run_id}/events` | harness | — | events_api_lite_harness_security_assurance_runs__run_id__events_get | contract-derived |
| `GET /api/lite/harness/security-assurance/runs/{run_id}/findings` | harness | — | findings_api_lite_harness_security_assurance_runs__run_id__findings_get | contract-derived |
| `GET /api/lite/harness/security-assurance/runs/{run_id}/report` | harness | — | report_api_lite_harness_security_assurance_runs__run_id__report_get | contract-derived |
| `GET /api/lite/harness/security-assurance/suites` | harness | — | suites_api_lite_harness_security_assurance_suites_get | contract-derived |
| `GET /api/lite/harness/session/{session_id}` | harness | — | session_status_api_lite_harness_session__session_id__get | contract-derived |
| `GET /api/lite/harness/status` | harness | — | status_api_lite_harness_status_get | contract-derived |
| `GET /api/lite/home/activity-cursor` | home | LiteHome | get_lite_home_activity_cursor_api_lite_home_activity_cursor_get | contract-derived |
| `GET /api/lite/home/activity-history` | home | LiteHome | get_lite_home_activity_history_api_lite_home_activity_history_get | contract-derived |
| `GET /api/lite/identity` | identity | — | get_lite_identity_api_lite_identity_get | contract-derived |
| `GET /api/lite/identity/owner-claim/status` | identity | LiteIdentity | owner_claim_status_api_lite_identity_owner_claim_status_get | contract-derived |
| `GET /api/lite/lifecycle/summary` | lifecycle | — | summary_api_lite_lifecycle_summary_get | contract-derived |
| `GET /api/lite/media-backup` | media-backup | — | lite_photo_backup_fleet_status_api_lite_media_backup_get | contract-derived |
| `GET /api/lite/owner-operations/client-pairings/{pairing_id}` | owner-operations | — | observe_client_pairing_api_lite_owner_operations_client_pairings__pairing_id__get | contract-derived |
| `GET /api/lite/owner-operations/pending` | owner-operations | — | owner_operation_pending_api_lite_owner_operations_pending_get | contract-derived |
| `GET /api/lite/owner-operations/{operation_id}` | owner-operations | — | get_owner_operation_api_lite_owner_operations__operation_id__get | contract-derived |
| `GET /api/lite/policy` | rules | LiteRules | get_lite_policy_api_lite_policy_get | contract-derived |
| `GET /api/lite/policy/decisions/{decision_id}` | rules | LiteRules | get_lite_policy_decision_api_lite_policy_decisions__decision_id__get | contract-derived |
| `GET /api/lite/policy/templates` | rules | — | get_lite_policy_templates_api_lite_policy_templates_get | contract-derived |
| `GET /api/lite/recovery` | recovery | — | get_lite_recovery_api_lite_recovery_get | contract-derived |
| `GET /api/lite/recovery/apps` | recovery | LiteRecovery | get_lite_recovery_apps_api_lite_recovery_apps_get | contract-derived |
| `GET /api/lite/recovery/apps/{app_id}` | recovery | — | get_lite_recovery_app_api_lite_recovery_apps__app_id__get | contract-derived |
| `GET /api/lite/recovery/apps/{app_id}/backup-targets` | recovery | — | get_lite_recovery_app_backup_targets_api_lite_recovery_apps__app_id__backup_targets_get | contract-derived |
| `GET /api/lite/recovery/backup-targets` | recovery | — | get_lite_backup_targets_api_lite_recovery_backup_targets_get | contract-derived |
| `GET /api/lite/recovery/backups` | recovery | — | list_lite_backups_api_lite_recovery_backups_get | contract-derived |
| `GET /api/lite/recovery/backups/{backup_id}` | recovery | — | get_lite_backup_api_lite_recovery_backups__backup_id__get | contract-derived |
| `GET /api/lite/recovery/database` | recovery | LiteRecovery | get_lite_database_recovery_api_lite_recovery_database_get | contract-derived |
| `GET /api/lite/recovery/database/backups` | recovery | — | list_lite_database_backups_api_lite_recovery_database_backups_get | contract-derived |
| `GET /api/lite/recovery/database/backups/{backup_id}` | recovery | — | get_lite_database_backup_api_lite_recovery_database_backups__backup_id__get | contract-derived |
| `GET /api/lite/recovery/database/restore/previews/{preview_id}` | recovery | — | get_lite_database_restore_preview_api_lite_recovery_database_restore_previews__preview_id__get | contract-derived |
| `GET /api/lite/recovery/database/restore/{restore_id}` | recovery | — | get_lite_database_restore_run_api_lite_recovery_database_restore__restore_id__get | contract-derived |
| `GET /api/lite/recovery/details` | recovery | LiteRecovery | get_lite_recovery_details_api_lite_recovery_details_get | contract-derived |
| `GET /api/lite/recovery/locations` | recovery | LiteRecovery | get_lite_recovery_locations_api_lite_recovery_locations_get | contract-derived |
| `GET /api/lite/recovery/maintenance` | recovery | — | get_lite_recovery_maintenance_api_lite_recovery_maintenance_get | contract-derived |
| `GET /api/lite/recovery/operations` | recovery | — | get_lite_recovery_operation_history_api_lite_recovery_operations_get | contract-derived |
| `GET /api/lite/recovery/receipts/{backup_id}` | recovery | — | get_lite_backup_receipt_api_lite_recovery_receipts__backup_id__get | contract-derived |
| `GET /api/lite/recovery/restore/checkpoints/{checkpoint_id}` | recovery | — | get_lite_restore_checkpoint_api_lite_recovery_restore_checkpoints__checkpoint_id__get | contract-derived |
| `GET /api/lite/recovery/restore/previews/{preview_id}` | recovery | — | get_lite_restore_preview_api_lite_recovery_restore_previews__preview_id__get | contract-derived |
| `GET /api/lite/recovery/restore/runs/{restore_id}` | recovery | — | get_lite_restore_run_api_lite_recovery_restore_runs__restore_id__get | contract-derived |
| `GET /api/lite/recovery/summary` | recovery | LiteRecovery | get_lite_recovery_summary_api_lite_recovery_summary_get | contract-derived |
| `GET /api/lite/release` | release | LiteReleaseUpdateCard | release_status_api_lite_release_get | contract-derived |
| `GET /api/lite/remote-access/readiness` | remote-access | — | get_lite_remote_access_readiness_api_lite_remote_access_readiness_get | contract-derived |
| `GET /api/lite/revisions` | home | LiteRevisionSyncBridge | get_lite_domain_revisions_api_lite_revisions_get | contract-derived |
| `GET /api/lite/runtime` | runtime | — | get_lite_runtime_contract_api_lite_runtime_get | contract-derived |
| `GET /api/lite/security` | security | — | get_lite_security_api_lite_security_get | contract-derived |
| `GET /api/lite/security/apps` | security | — | get_lite_security_apps_api_lite_security_apps_get | contract-derived |
| `GET /api/lite/security/apps/{app_id}` | security | — | get_lite_security_app_api_lite_security_apps__app_id__get | contract-derived |
| `GET /api/lite/security/details/{run_id}` | security | — | get_lite_security_details_api_lite_security_details__run_id__get | contract-derived |
| `GET /api/lite/security/events` | security | — | get_lite_security_events_api_lite_security_events_get | contract-derived |
| `GET /api/lite/security/evidence/{run_id}` | security | — | get_lite_security_evidence_api_lite_security_evidence__run_id__get | contract-derived |
| `GET /api/lite/security/evidence/{run_id}/summary` | security | LiteSecurity | get_lite_security_evidence_summary_api_lite_security_evidence__run_id__summary_get | contract-derived |
| `GET /api/lite/security/freshness` | security | LiteSecurity | get_lite_security_freshness_api_lite_security_freshness_get | contract-derived |
| `GET /api/lite/security/history` | security | LiteSecurity | get_lite_security_history_api_lite_security_history_get | contract-derived |
| `GET /api/lite/security/profiles/{profile}` | security | LiteSecurity | get_lite_security_profile_api_lite_security_profiles__profile__get | contract-derived |
| `GET /api/lite/security/progress` | security | LiteSecurity | get_lite_security_progress_api_lite_security_progress_get | contract-derived |
| `GET /api/lite/security/runs/{run_id}` | security | — | get_lite_security_run_api_lite_security_runs__run_id__get | contract-derived |
| `GET /api/lite/security/summary` | security | LiteSecurity | get_lite_security_summary_api_lite_security_summary_get | contract-derived |
| `GET /api/lite/status` | home | — | get_lite_status_api_lite_status_get | contract-derived |
| `GET /api/lite/system-health/apps/{app_id}` | system-health | — | system_health_app_diagnostics_api_lite_system_health_apps__app_id__get | contract-derived |
| `GET /api/lite/system-health/configuration-drift` | system-health | LiteSystemHealth | system_health_configuration_drift_api_lite_system_health_configuration_drift_get | contract-derived |
| `GET /api/lite/system-health/dependencies` | system-health | LiteSystemHealth | system_health_dependencies_api_lite_system_health_dependencies_get | contract-derived |
| `GET /api/lite/system-health/history` | system-health | LiteSystemHealth | system_health_history_api_lite_system_health_history_get | contract-derived |
| `GET /api/lite/system-health/incidents` | system-health | LiteSystemHealth | system_health_incidents_api_lite_system_health_incidents_get | contract-derived |
| `GET /api/lite/system-health/incidents/{incident_id}` | system-health | LiteSystemHealth | system_health_incident_api_lite_system_health_incidents__incident_id__get | contract-derived |
| `GET /api/lite/system-health/incidents/{incident_id}/decisions` | system-health | LiteSystemHealth | system_health_decisions_api_lite_system_health_incidents__incident_id__decisions_get | contract-derived |
| `GET /api/lite/system-health/infrastructure` | system-health | LiteSystemHealth | system_health_infrastructure_api_lite_system_health_infrastructure_get | contract-derived |
| `GET /api/lite/system-health/intelligence` | system-health | LiteSystemHealth | system_health_intelligence_api_lite_system_health_intelligence_get | contract-derived |
| `GET /api/lite/system-health/maintenance` | system-health | — | system_health_maintenance_history_api_lite_system_health_maintenance_get | contract-derived |
| `GET /api/lite/system-health/policies` | system-health | LiteSystemHealth | system_health_policies_api_lite_system_health_policies_get | contract-derived |
| `GET /api/lite/system-health/repairs` | system-health | — | system_health_repairs_api_lite_system_health_repairs_get | contract-derived |
| `GET /api/lite/system-health/resources` | system-health | LiteSystemHealth | system_health_resources_api_lite_system_health_resources_get | contract-derived |
| `GET /api/lite/system-health/summary` | system-health | LiteHome, LiteSystemHealth | system_health_summary_api_lite_system_health_summary_get | contract-derived |
| `GET /api/lite/system/activity-summary` | system | LiteHome | get_lite_activity_summary_api_lite_system_activity_summary_get | contract-derived |
| `GET /api/lite/system/agent` | system | — | get_lite_system_agent_api_lite_system_agent_get | contract-derived |
| `GET /api/lite/system/health` | system | — | get_lite_system_health_api_lite_system_health_get | contract-derived |
| `GET /api/lite/system/nats-readiness` | system | — | get_lite_nats_readiness_api_lite_system_nats_readiness_get | contract-derived |
| `GET /api/lite/system/processes` | system | — | get_lite_system_processes_api_lite_system_processes_get | contract-derived |
| `GET /api/lite/system/sqlite-health` | system | — | get_lite_sqlite_health_api_lite_system_sqlite_health_get | contract-derived |
| `GET /api/lite/system/storage-pressure` | system | — | get_lite_storage_pressure_api_lite_system_storage_pressure_get | contract-derived |
| `GET /api/lite/system/supervisor` | system | — | get_lite_system_supervisor_api_lite_system_supervisor_get | contract-derived |
| `GET /api/lite/system/telemetry-thresholds` | system | — | get_lite_telemetry_thresholds_api_lite_system_telemetry_thresholds_get | contract-derived |
| `GET /health` | platform | — | health_health_get | contract-derived |
| `GET /ready` | platform | — | ready_ready_get | contract-derived |
| `POST /api/lite/apps/photoprism/storage-mappings` | apps | — | create_photoprism_storage_mapping_api_lite_apps_photoprism_storage_mappings_post | contract-derived |
| `POST /api/lite/apps/{app_id}/actions/{action_id}` | apps | — | run_lite_app_action_api_lite_apps__app_id__actions__action_id__post | contract-derived |
| `POST /api/lite/apps/{app_id}/backup` | apps | LiteRecovery | start_lite_app_backup_api_lite_apps__app_id__backup_post | contract-derived |
| `POST /api/lite/apps/{app_id}/backup/storage-device` | apps | — | start_lite_app_backup_to_storage_device_api_lite_apps__app_id__backup_storage_device_post | contract-derived |
| `POST /api/lite/apps/{app_id}/credentials` | apps | — | update_lite_app_credentials_api_lite_apps__app_id__credentials_post | contract-derived |
| `POST /api/lite/apps/{app_id}/restore/preview` | apps | — | start_lite_app_restore_preview_api_lite_apps__app_id__restore_preview_post | contract-derived |
| `POST /api/lite/apps/{app_id}/update/apply` | apps | — | apply_lite_app_update_api_lite_apps__app_id__update_apply_post | contract-derived |
| `POST /api/lite/catalog/install` | apps | — | install_lite_catalog_item_api_lite_catalog_install_post | contract-derived |
| `POST /api/lite/catalog/remove` | apps | — | remove_lite_catalog_item_api_lite_catalog_remove_post | contract-derived |
| `POST /api/lite/devices/{node_id}/photo-backup` | devices | — | start_lite_photo_backup_api_lite_devices__node_id__photo_backup_post | contract-derived |
| `POST /api/lite/devices/{node_id}/photo-backup/acceptance-fixture` | devices | — | prepare_lite_photo_backup_acceptance_fixture_api_lite_devices__node_id__photo_backup_acceptance_fixture_post | contract-derived |
| `POST /api/lite/devices/{node_id}/photo-backup/cancel` | devices | — | cancel_lite_photo_backup_api_lite_devices__node_id__photo_backup_cancel_post | contract-derived |
| `POST /api/lite/devices/{node_id}/photo-backup/repair` | devices | — | repair_lite_photo_backup_tools_api_lite_devices__node_id__photo_backup_repair_post | contract-derived |
| `POST /api/lite/diagnostics/frontend-lifecycle` | diagnostics | — | record_frontend_lifecycle_diagnostics_api_lite_diagnostics_frontend_lifecycle_post | contract-derived |
| `POST /api/lite/enterprise/identity/enrollment/consume` | enterprise | — | legacy_person_claim_consume_api_lite_enterprise_identity_enrollment_consume_post | contract-derived |
| `POST /api/lite/enterprise/identity/enrollment/passkey/options` | enterprise | — | legacy_person_claim_passkey_options_api_lite_enterprise_identity_enrollment_passkey_options_post | contract-derived |
| `POST /api/lite/enterprise/identity/enrollment/passkey/verify` | enterprise | — | legacy_person_claim_passkey_verify_api_lite_enterprise_identity_enrollment_passkey_verify_post | contract-derived |
| `POST /api/lite/enterprise/identity/passkeys/login/options` | enterprise | — | enterprise_passkey_login_options_api_lite_enterprise_identity_passkeys_login_options_post | contract-derived |
| `POST /api/lite/enterprise/identity/passkeys/login/verify` | enterprise | — | enterprise_passkey_login_verify_api_lite_enterprise_identity_passkeys_login_verify_post | contract-derived |
| `POST /api/lite/enterprise/identity/people` | enterprise | — | create_enterprise_person_api_lite_enterprise_identity_people_post | contract-derived |
| `POST /api/lite/enterprise/identity/people/{human_id}/invite` | enterprise | — | legacy_enterprise_person_invite_api_lite_enterprise_identity_people__human_id__invite_post | contract-derived |
| `POST /api/lite/enterprise/identity/people/{human_id}/passkey/options` | enterprise | — | enterprise_person_managed_passkey_options_api_lite_enterprise_identity_people__human_id__passkey_options_post | contract-derived |
| `POST /api/lite/enterprise/identity/people/{human_id}/passkey/verify` | enterprise | — | enterprise_person_managed_passkey_verify_api_lite_enterprise_identity_people__human_id__passkey_verify_post | contract-derived |
| `POST /api/lite/enterprise/identity/people/{human_id}/reactivate` | enterprise | — | reactivate_enterprise_person_api_lite_enterprise_identity_people__human_id__reactivate_post | contract-derived |
| `POST /api/lite/enterprise/identity/people/{human_id}/reset-access` | enterprise | — | reset_enterprise_person_access_api_lite_enterprise_identity_people__human_id__reset_access_post | contract-derived |
| `POST /api/lite/enterprise/identity/people/{human_id}/suspend` | enterprise | — | suspend_enterprise_person_api_lite_enterprise_identity_people__human_id__suspend_post | contract-derived |
| `POST /api/lite/enterprise/rules/activations` | enterprise | — | activate_api_lite_enterprise_rules_activations_post | contract-derived |
| `POST /api/lite/enterprise/rules/activations/{operation_id}/resolve` | enterprise | — | resolve_activation_api_lite_enterprise_rules_activations__operation_id__resolve_post | contract-derived |
| `POST /api/lite/enterprise/rules/approvals/{approval_id}` | enterprise | — | transition_approval_api_lite_enterprise_rules_approvals__approval_id__post | contract-derived |
| `POST /api/lite/enterprise/rules/exceptions` | enterprise | — | create_exception_api_lite_enterprise_rules_exceptions_post | contract-derived |
| `POST /api/lite/enterprise/rules/exceptions/{exception_id}/revoke` | enterprise | — | revoke_exception_api_lite_enterprise_rules_exceptions__exception_id__revoke_post | contract-derived |
| `POST /api/lite/enterprise/rules/revisions` | enterprise | — | create_revision_api_lite_enterprise_rules_revisions_post | contract-derived |
| `POST /api/lite/enterprise/rules/rollbacks` | enterprise | — | rollback_api_lite_enterprise_rules_rollbacks_post | contract-derived |
| `POST /api/lite/enterprise/rules/simulations` | enterprise | — | simulate_api_lite_enterprise_rules_simulations_post | contract-derived |
| `POST /api/lite/enterprise/rules/source-sync` | enterprise | — | source_sync_api_lite_enterprise_rules_source_sync_post | contract-derived |
| `POST /api/lite/fleet/add-device` | devices | LiteDevices | add_lite_device_api_lite_fleet_add_device_post | contract-derived |
| `POST /api/lite/fleet/agent/bootstrap-blocked` | devices | — | lite_fleet_agent_bootstrap_blocked_api_lite_fleet_agent_bootstrap_blocked_post | contract-derived |
| `POST /api/lite/fleet/agent/bootstrap.env` | devices | — | lite_fleet_agent_bootstrap_env_api_lite_fleet_agent_bootstrap_env_post | contract-derived |
| `POST /api/lite/fleet/devices/{node_id}/restart-agent` | devices | LiteDevices | restart_lite_fleet_agent_api_lite_fleet_devices__node_id__restart_agent_post | contract-derived |
| `POST /api/lite/fleet/invites/{invite_id}/revoke` | devices | — | revoke_lite_fleet_invite_api_lite_fleet_invites__invite_id__revoke_post | contract-derived |
| `POST /api/lite/fleet/remove-device` | devices | LiteDevices | remove_lite_device_api_lite_fleet_remove_device_post | contract-derived |
| `POST /api/lite/harness/bootstrap/challenge` | harness | — | bootstrap_challenge_api_lite_harness_bootstrap_challenge_post | contract-derived |
| `POST /api/lite/harness/bootstrap/complete` | harness | — | bootstrap_complete_api_lite_harness_bootstrap_complete_post | contract-derived |
| `POST /api/lite/harness/bootstrap/grants` | harness | — | bootstrap_grant_api_lite_harness_bootstrap_grants_post | contract-derived |
| `POST /api/lite/harness/browser/bridge` | harness | — | browser_bridge_api_lite_harness_browser_bridge_post | contract-derived |
| `POST /api/lite/harness/challenge` | harness | — | challenge_api_lite_harness_challenge_post | contract-derived |
| `POST /api/lite/harness/principal/revoke` | harness | — | revoke_authenticated_principal_api_lite_harness_principal_revoke_post | contract-derived |
| `POST /api/lite/harness/principals` | harness | — | register_principal_api_lite_harness_principals_post | contract-derived |
| `POST /api/lite/harness/principals/{principal_id}/revoke` | harness | — | revoke_principal_api_lite_harness_principals__principal_id__revoke_post | contract-derived |
| `POST /api/lite/harness/qualification/enroll` | harness | — | qualification_enroll_api_lite_harness_qualification_enroll_post | contract-derived |
| `POST /api/lite/harness/recovery/authorize` | harness | — | recovery_authorize_api_lite_harness_recovery_authorize_post | contract-derived |
| `POST /api/lite/harness/security-assurance/faults/{fault_id}` | harness | — | execute_fault_api_lite_harness_security_assurance_faults__fault_id__post | contract-derived |
| `POST /api/lite/harness/security-assurance/policy-sync` | harness | — | policy_sync_api_lite_harness_security_assurance_policy_sync_post | contract-derived |
| `POST /api/lite/harness/security-assurance/runs` | harness | — | create_run_api_lite_harness_security_assurance_runs_post | contract-derived |
| `POST /api/lite/harness/security-assurance/runs/{run_id}/cancel` | harness | — | cancel_api_lite_harness_security_assurance_runs__run_id__cancel_post | contract-derived |
| `POST /api/lite/harness/security-assurance/runs/{run_id}/resume` | harness | — | resume_api_lite_harness_security_assurance_runs__run_id__resume_post | contract-derived |
| `POST /api/lite/harness/session` | harness | — | session_api_lite_harness_session_post | contract-derived |
| `POST /api/lite/home/activity-cursor/review` | home | LiteHome | review_lite_home_activity_api_lite_home_activity_cursor_review_post | contract-derived |
| `POST /api/lite/identity/login` | identity | LiteIdentity | login_lite_identity_api_lite_identity_login_post | contract-derived |
| `POST /api/lite/identity/logout` | identity | LiteIdentity | logout_lite_identity_api_lite_identity_logout_post | contract-derived |
| `POST /api/lite/identity/owner-claim` | identity | — | issue_lite_owner_claim_api_lite_identity_owner_claim_post | contract-derived |
| `POST /api/lite/identity/owner-claim/consume` | identity | LiteIdentity | consume_lite_owner_claim_api_lite_identity_owner_claim_consume_post | contract-derived |
| `POST /api/lite/identity/owner-claim/passkey/options` | identity | LiteIdentity | owner_claim_passkey_options_api_lite_identity_owner_claim_passkey_options_post | contract-derived |
| `POST /api/lite/identity/owner-claim/passkey/verify` | identity | LiteIdentity | owner_claim_passkey_verify_api_lite_identity_owner_claim_passkey_verify_post | contract-derived |
| `POST /api/lite/identity/passkeys/login/options` | identity | — | passkey_login_options_api_lite_identity_passkeys_login_options_post | contract-derived |
| `POST /api/lite/identity/passkeys/login/verify` | identity | — | passkey_login_verify_api_lite_identity_passkeys_login_verify_post | contract-derived |
| `POST /api/lite/identity/passkeys/registration/options` | identity | LiteIdentity | passkey_registration_options_api_lite_identity_passkeys_registration_options_post | contract-derived |
| `POST /api/lite/identity/passkeys/registration/verify` | identity | LiteIdentity | passkey_registration_verify_api_lite_identity_passkeys_registration_verify_post | contract-derived |
| `POST /api/lite/identity/password` | identity | LiteIdentity | change_lite_identity_password_api_lite_identity_password_post | contract-derived |
| `POST /api/lite/identity/recover` | identity | LiteIdentity | recover_lite_identity_api_lite_identity_recover_post | contract-derived |
| `POST /api/lite/identity/recovery/regenerate` | identity | LiteIdentity | regenerate_lite_identity_recovery_api_lite_identity_recovery_regenerate_post | contract-derived |
| `POST /api/lite/identity/rotate` | identity | — | rotate_lite_identity_api_lite_identity_rotate_post | contract-derived |
| `POST /api/lite/identity/sessions/revoke-others` | identity | LiteIdentity | revoke_other_lite_identity_sessions_api_lite_identity_sessions_revoke_others_post | contract-derived |
| `POST /api/lite/identity/setup` | identity | LiteIdentity | setup_lite_identity_api_lite_identity_setup_post | contract-derived |
| `POST /api/lite/identity/step-up/options` | identity | LiteIdentity, LiteIdentityEnterprise, LiteRules, LiteRulesEnterprise | passkey_step_up_options_api_lite_identity_step_up_options_post | contract-derived |
| `POST /api/lite/identity/step-up/verify` | identity | LiteIdentity, LiteIdentityEnterprise, LiteRules, LiteRulesEnterprise | passkey_step_up_verify_api_lite_identity_step_up_verify_post | contract-derived |
| `POST /api/lite/lifecycle/boundary` | lifecycle | — | issue_boundary_api_lite_lifecycle_boundary_post | contract-derived |
| `POST /api/lite/lifecycle/boundary/review` | lifecycle | — | review_boundary_api_lite_lifecycle_boundary_review_post | contract-derived |
| `POST /api/lite/lifecycle/boundary/revoke` | lifecycle | — | revoke_boundary_api_lite_lifecycle_boundary_revoke_post | contract-derived |
| `POST /api/lite/lifecycle/candidate/consent` | lifecycle | — | record_candidate_consent_api_lite_lifecycle_candidate_consent_post | contract-derived |
| `POST /api/lite/lifecycle/candidate/consent/review` | lifecycle | — | review_candidate_consent_api_lite_lifecycle_candidate_consent_review_post | contract-derived |
| `POST /api/lite/lifecycle/candidate/consent/revoke` | lifecycle | — | revoke_candidate_consent_api_lite_lifecycle_candidate_consent_revoke_post | contract-derived |
| `POST /api/lite/lifecycle/capability/activation` | lifecycle | — | activate_capability_api_lite_lifecycle_capability_activation_post | contract-derived |
| `POST /api/lite/lifecycle/capability/activation/review` | lifecycle | — | review_capability_activation_api_lite_lifecycle_capability_activation_review_post | contract-derived |
| `POST /api/lite/lifecycle/capability/activation/revoke` | lifecycle | — | revoke_capability_api_lite_lifecycle_capability_activation_revoke_post | contract-derived |
| `POST /api/lite/lifecycle/policy/execution` | lifecycle | — | admit_policy_execution_api_lite_lifecycle_policy_execution_post | contract-derived |
| `POST /api/lite/lifecycle/policy/execution/review` | lifecycle | — | review_policy_execution_api_lite_lifecycle_policy_execution_review_post | contract-derived |
| `POST /api/lite/lifecycle/policy/execution/revoke` | lifecycle | — | revoke_policy_execution_api_lite_lifecycle_policy_execution_revoke_post | contract-derived |
| `POST /api/lite/lifecycle/preferences/review` | lifecycle | — | review_preferences_api_lite_lifecycle_preferences_review_post | contract-derived |
| `POST /api/lite/lifecycle/release/preparation` | lifecycle | — | admit_release_preparation_api_lite_lifecycle_release_preparation_post | contract-derived |
| `POST /api/lite/lifecycle/release/preparation/review` | lifecycle | — | review_release_preparation_api_lite_lifecycle_release_preparation_review_post | contract-derived |
| `POST /api/lite/lifecycle/release/preparation/revoke` | lifecycle | — | revoke_release_preparation_api_lite_lifecycle_release_preparation_revoke_post | contract-derived |
| `POST /api/lite/lifecycle/release/qualification/preparation` | lifecycle | — | admit_machine_release_preparation_api_lite_lifecycle_release_qualification_preparation_post | contract-derived |
| `POST /api/lite/owner-operations/client-pairings` | owner-operations | — | request_client_pairing_api_lite_owner_operations_client_pairings_post | contract-derived |
| `POST /api/lite/owner-operations/client-pairings/cancel-challenge` | owner-operations | — | issue_client_pairing_cancel_challenge_api_lite_owner_operations_client_pairings_cancel_challenge_post | contract-derived |
| `POST /api/lite/owner-operations/client-pairings/challenge` | owner-operations | — | issue_client_pairing_challenge_api_lite_owner_operations_client_pairings_challenge_post | contract-derived |
| `POST /api/lite/owner-operations/client-pairings/observer-challenge` | owner-operations | — | issue_client_pairing_observer_challenge_api_lite_owner_operations_client_pairings_observer_challenge_post | contract-derived |
| `POST /api/lite/owner-operations/client-pairings/{pairing_id}/cancel` | owner-operations | — | cancel_client_pairing_api_lite_owner_operations_client_pairings__pairing_id__cancel_post | contract-derived |
| `POST /api/lite/owner-operations/clients` | owner-operations | — | register_owner_operation_client_api_lite_owner_operations_clients_post | contract-derived |
| `POST /api/lite/owner-operations/clients/challenge` | owner-operations | — | issue_owner_operation_client_challenge_api_lite_owner_operations_clients_challenge_post | contract-derived |
| `POST /api/lite/owner-operations/clients/pairings/{pairing_id}/approve` | owner-operations | LiteIdentity | approve_client_pairing_api_lite_owner_operations_clients_pairings__pairing_id__approve_post | contract-derived |
| `POST /api/lite/owner-operations/clients/pairings/{pairing_id}/reject` | owner-operations | LiteIdentity | reject_client_pairing_api_lite_owner_operations_clients_pairings__pairing_id__reject_post | contract-derived |
| `POST /api/lite/owner-operations/clients/{client_id}/revoke` | owner-operations | LiteIdentity | revoke_owner_operation_client_api_lite_owner_operations_clients__client_id__revoke_post | contract-derived |
| `POST /api/lite/owner-operations/observer-challenge` | owner-operations | — | issue_owner_operation_observer_challenge_api_lite_owner_operations_observer_challenge_post | contract-derived |
| `POST /api/lite/owner-operations/pending/{operation_id}/approve` | owner-operations | LiteIdentity | approve_owner_operation_api_lite_owner_operations_pending__operation_id__approve_post | contract-derived |
| `POST /api/lite/owner-operations/pending/{operation_id}/reject` | owner-operations | LiteIdentity | reject_owner_operation_api_lite_owner_operations_pending__operation_id__reject_post | contract-derived |
| `POST /api/lite/owner-operations/request-challenge` | owner-operations | — | issue_owner_operation_request_challenge_api_lite_owner_operations_request_challenge_post | contract-derived |
| `POST /api/lite/owner-operations/requests` | owner-operations | — | submit_owner_operation_request_api_lite_owner_operations_requests_post | contract-derived |
| `POST /api/lite/owner-operations/{operation_id}/cancel` | owner-operations | — | cancel_owner_operation_api_lite_owner_operations__operation_id__cancel_post | contract-derived |
| `POST /api/lite/policy/apply` | rules | — | apply_lite_policy_api_lite_policy_apply_post | contract-derived |
| `POST /api/lite/recovery/apps/{app_id}/backup` | recovery | — | backup_lite_app_api_lite_recovery_apps__app_id__backup_post | contract-derived |
| `POST /api/lite/recovery/apps/{app_id}/backup-to-target` | recovery | — | backup_lite_app_to_target_api_lite_recovery_apps__app_id__backup_to_target_post | contract-derived |
| `POST /api/lite/recovery/apps/{app_id}/restore` | recovery | — | restore_lite_app_api_lite_recovery_apps__app_id__restore_post | contract-derived |
| `POST /api/lite/recovery/apps/{app_id}/restore/preview` | recovery | — | preview_lite_app_restore_api_lite_recovery_apps__app_id__restore_preview_post | contract-derived |
| `POST /api/lite/recovery/backup` | recovery | LiteRecovery | backup_lite_api_lite_recovery_backup_post | contract-derived |
| `POST /api/lite/recovery/backups/{backup_id}/verify` | recovery | LiteRecovery | verify_lite_backup_api_lite_recovery_backups__backup_id__verify_post | contract-derived |
| `POST /api/lite/recovery/database/backup` | recovery | LiteRecovery | backup_lite_database_api_lite_recovery_database_backup_post | contract-derived |
| `POST /api/lite/recovery/database/backups/{backup_id}/preview` | recovery | LiteRecovery | preview_lite_database_restore_api_lite_recovery_database_backups__backup_id__preview_post | contract-derived |
| `POST /api/lite/recovery/database/backups/{backup_id}/restore` | recovery | LiteRecovery | restore_lite_database_api_lite_recovery_database_backups__backup_id__restore_post | contract-derived |
| `POST /api/lite/recovery/database/backups/{backup_id}/verify` | recovery | LiteRecovery | verify_lite_database_backup_api_lite_recovery_database_backups__backup_id__verify_post | contract-derived |
| `POST /api/lite/recovery/locations/discover` | recovery | LiteRecovery | discover_lite_recovery_location_api_lite_recovery_locations_discover_post | contract-derived |
| `POST /api/lite/recovery/locations/forget` | recovery | LiteRecovery | forget_lite_recovery_location_api_lite_recovery_locations_forget_post | contract-derived |
| `POST /api/lite/recovery/locations/select` | recovery | LiteRecovery | select_lite_recovery_location_api_lite_recovery_locations_select_post | contract-derived |
| `POST /api/lite/recovery/maintenance/checkpoint` | recovery | — | run_lite_recovery_checkpoint_api_lite_recovery_maintenance_checkpoint_post | contract-derived |
| `POST /api/lite/recovery/maintenance/retention` | recovery | — | run_lite_recovery_retention_api_lite_recovery_maintenance_retention_post | contract-derived |
| `POST /api/lite/recovery/restore` | recovery | LiteRecovery | restore_lite_api_lite_recovery_restore_post | contract-derived |
| `POST /api/lite/recovery/restore/preview` | recovery | LiteRecovery | preview_lite_restore_api_lite_recovery_restore_preview_post | contract-derived |
| `POST /api/lite/release/apply` | release | LiteReleaseUpdateCard | release_apply_api_lite_release_apply_post | contract-derived |
| `POST /api/lite/release/check` | release | LiteReleaseUpdateCard | release_check_api_lite_release_check_post | contract-derived |
| `POST /api/lite/security/apps/{app_id}/check` | security | LiteSecurity | check_lite_security_app_api_lite_security_apps__app_id__check_post | contract-derived |
| `POST /api/lite/security/check` | security | LiteSecurity | check_lite_security_api_lite_security_check_post | contract-derived |
| `POST /api/lite/security/scan` | security | — | scan_lite_security_api_lite_security_scan_post | contract-derived |
| `POST /api/lite/system-health/diagnostic-export` | system-health | — | system_health_diagnostic_export_api_lite_system_health_diagnostic_export_post | contract-derived |
| `POST /api/lite/system-health/incidents/{incident_id}/diagnose` | system-health | LiteSystemHealth | system_health_diagnose_api_lite_system_health_incidents__incident_id__diagnose_post | contract-derived |
| `POST /api/lite/system-health/incidents/{incident_id}/preflight` | system-health | LiteSystemHealth | system_health_preflight_api_lite_system_health_incidents__incident_id__preflight_post | contract-derived |
| `POST /api/lite/system-health/incidents/{incident_id}/repair` | system-health | LiteSystemHealth | system_health_repair_api_lite_system_health_incidents__incident_id__repair_post | contract-derived |
| `POST /api/lite/system-health/maintenance` | system-health | — | system_health_maintenance_request_api_lite_system_health_maintenance_post | contract-derived |
| `POST /api/lite/system-health/maintenance/{command_id}/cancel` | system-health | — | system_health_cancel_maintenance_api_lite_system_health_maintenance__command_id__cancel_post | contract-derived |
| `POST /api/lite/system-health/maintenance/{command_id}/resolve` | system-health | — | system_health_resolve_maintenance_api_lite_system_health_maintenance__command_id__resolve_post | contract-derived |
| `POST /api/lite/system-health/recovery-requests/{request_id}/cancel` | system-health | — | system_health_cancel_request_api_lite_system_health_recovery_requests__request_id__cancel_post | contract-derived |
| `PUT /api/lite/enterprise/identity/members/{human_id}` | enterprise | — | update_enterprise_member_api_lite_enterprise_identity_members__human_id__put | contract-derived |
| `PUT /api/lite/enterprise/identity/mode` | enterprise | — | update_enterprise_mode_api_lite_enterprise_identity_mode_put | contract-derived |
| `PUT /api/lite/fleet/devices/{device_id}/display-model` | devices | — | update_lite_device_display_model_api_lite_fleet_devices__device_id__display_model_put | contract-derived |
| `PUT /api/lite/fleet/devices/{device_id}/roles` | devices | — | change_lite_device_roles_api_lite_fleet_devices__device_id__roles_put | contract-derived |
| `PUT /api/lite/identity/passkeys/{credential_id}` | identity | LiteIdentity | rename_lite_passkey_api_lite_identity_passkeys__credential_id__put | contract-derived |
| `PUT /api/lite/lifecycle/preferences` | lifecycle | — | preferences_api_lite_lifecycle_preferences_put | contract-derived |
| `PUT /api/lite/system-health/automatic-policy` | system-health | — | system_health_automatic_policy_api_lite_system_health_automatic_policy_put | contract-derived |
| `PUT /api/lite/system-health/preferences` | system-health | — | system_health_preferences_api_lite_system_health_preferences_put | contract-derived |

## UI → API

| UI | APIs |
| --- | --- |
| LiteApp | GET /api/lite/apps/{app_id}/actions, GET /api/lite/catalog |
| LiteDevices | GET /api/lite/devices/{device_id}/removal-assessment, GET /api/lite/fleet, GET /api/lite/fleet/devices/{node_id}/restart-agent/status, POST /api/lite/fleet/add-device, POST /api/lite/fleet/devices/{node_id}/restart-agent, POST /api/lite/fleet/remove-device |
| LiteHome | GET /api/lite/home/activity-cursor, GET /api/lite/home/activity-history, GET /api/lite/system-health/summary, GET /api/lite/system/activity-summary, POST /api/lite/home/activity-cursor/review |
| LiteIdentity | GET /api/lite/identity/owner-claim/status, POST /api/lite/identity/login, POST /api/lite/identity/logout, POST /api/lite/identity/owner-claim/consume, POST /api/lite/identity/owner-claim/passkey/options, POST /api/lite/identity/owner-claim/passkey/verify, POST /api/lite/identity/passkeys/registration/options, POST /api/lite/identity/passkeys/registration/verify, POST /api/lite/identity/password, POST /api/lite/identity/recover, POST /api/lite/identity/recovery/regenerate, POST /api/lite/identity/sessions/revoke-others, POST /api/lite/identity/setup, POST /api/lite/identity/step-up/options, POST /api/lite/identity/step-up/verify, POST /api/lite/owner-operations/clients/pairings/{pairing_id}/approve, POST /api/lite/owner-operations/clients/pairings/{pairing_id}/reject, POST /api/lite/owner-operations/clients/{client_id}/revoke, POST /api/lite/owner-operations/pending/{operation_id}/approve, POST /api/lite/owner-operations/pending/{operation_id}/reject, PUT /api/lite/identity/passkeys/{credential_id} |
| LiteIdentityEnterprise | POST /api/lite/identity/step-up/options, POST /api/lite/identity/step-up/verify |
| LiteRecovery | GET /api/lite/recovery/apps, GET /api/lite/recovery/database, GET /api/lite/recovery/details, GET /api/lite/recovery/locations, GET /api/lite/recovery/summary, POST /api/lite/apps/{app_id}/backup, POST /api/lite/recovery/backup, POST /api/lite/recovery/backups/{backup_id}/verify, POST /api/lite/recovery/database/backup, POST /api/lite/recovery/database/backups/{backup_id}/preview, POST /api/lite/recovery/database/backups/{backup_id}/restore, POST /api/lite/recovery/database/backups/{backup_id}/verify, POST /api/lite/recovery/locations/discover, POST /api/lite/recovery/locations/forget, POST /api/lite/recovery/locations/select, POST /api/lite/recovery/restore, POST /api/lite/recovery/restore/preview |
| LiteReleaseUpdateCard | GET /api/lite/release, POST /api/lite/release/apply, POST /api/lite/release/check |
| LiteRevisionSyncBridge | GET /api/lite/revisions |
| LiteRules | GET /api/lite/policy, GET /api/lite/policy/decisions/{decision_id}, POST /api/lite/identity/step-up/options, POST /api/lite/identity/step-up/verify |
| LiteRulesEnterprise | GET /api/lite/fleet, POST /api/lite/identity/step-up/options, POST /api/lite/identity/step-up/verify |
| LiteSecurity | GET /api/lite/security/evidence/{run_id}/summary, GET /api/lite/security/freshness, GET /api/lite/security/history, GET /api/lite/security/profiles/{profile}, GET /api/lite/security/progress, GET /api/lite/security/summary, POST /api/lite/security/apps/{app_id}/check, POST /api/lite/security/check |
| LiteSystemHealth | GET /api/lite/system-health/configuration-drift, GET /api/lite/system-health/dependencies, GET /api/lite/system-health/history, GET /api/lite/system-health/incidents, GET /api/lite/system-health/incidents/{incident_id}, GET /api/lite/system-health/incidents/{incident_id}/decisions, GET /api/lite/system-health/infrastructure, GET /api/lite/system-health/intelligence, GET /api/lite/system-health/policies, GET /api/lite/system-health/resources, GET /api/lite/system-health/summary, POST /api/lite/system-health/incidents/{incident_id}/diagnose, POST /api/lite/system-health/incidents/{incident_id}/preflight, POST /api/lite/system-health/incidents/{incident_id}/repair |
