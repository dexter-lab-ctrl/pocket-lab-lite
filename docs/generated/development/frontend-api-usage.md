---
title: "Frontend API usage"
description: "Module-level frontend to FastAPI Lite route ownership and compatibility."
status: verified
generated: true
audience: development
source_commit: uncommitted
generated_at: uncommitted
generator: scripts/docs/lite/generate_platform_catalogs.py
generator_version: 1
source_fingerprint: 2b4d7f93e7df1c6a582738c6ed1e68f63d3366a346ea69d49e38d767c866a386
schema_revision: 1
validation_status: generated
---

<div class="pl-page-meta" markdown>
<span class="pl-status pl-status--verified">Verified</span>
<span class="pl-status pl-status--patch-provided">Source generated</span>
</div>

# Frontend API usage

| Source module | Owner | Method | Route | Kind | Mocked | Resolution |
| --- | --- | --- | --- | --- | --- | --- |
| src/hooks/useLiteHotPathDiagnostics.js | liteApi.hotPathDiagnostics | GET | `/api/lite/diagnostics/runtime` | query | no | static |
| src/hooks/useLiteSecurityEvents.js | liteApi.securityProgress | GET | `/api/lite/security/progress` | query | no | static |
| src/hooks/useLiteStatus.js | liteApi.status | GET | `/api/lite/status` | query | no | static |
| src/lite/LiteApp.jsx | liteApi.appActions | GET | `/api/lite/apps/photoprism/actions` | query | no | static |
| src/lite/LiteApp.jsx | liteApi.appActions | GET | `/api/lite/apps/{param}/actions` | query | no | dynamic |
| src/lite/LiteApp.jsx | liteApi.catalog | GET | `/api/lite/catalog` | query | no | static |
| src/lite/LiteDevices.jsx | liteApi.deviceRemovalAssessment | GET | `/api/lite/devices/{param}/removal-assessment` | query | no | dynamic |
| src/lite/LiteDevices.jsx | liteApi.fleet | GET | `/api/lite/fleet` | query | no | static |
| src/lite/LiteDevices.jsx | liteApi.addDevice | POST | `/api/lite/fleet/add-device` | mutation | no | static |
| src/lite/LiteDevices.jsx | liteApi.restartDeviceAgent | POST | `/api/lite/fleet/devices/{param}/restart-agent` | mutation | no | dynamic |
| src/lite/LiteDevices.jsx | liteApi.restartDeviceAgentStatus | GET | `/api/lite/fleet/devices/{param}/restart-agent/status` | query | no | dynamic |
| src/lite/LiteDevices.jsx | liteApi.removeDevice | POST | `/api/lite/fleet/remove-device` | mutation | no | static |
| src/lite/LiteHome.jsx | liteApi.homeActivityCursor | GET | `/api/lite/home/activity-cursor` | query | no | static |
| src/lite/LiteHome.jsx | liteApi.reviewHomeActivityCursor | POST | `/api/lite/home/activity-cursor/review` | mutation | no | static |
| src/lite/LiteHome.jsx | liteApi.homeActivityHistory | GET | `/api/lite/home/activity-history` | query | no | static |
| src/lite/LiteHome.jsx | liteApi.healthIntelligenceSummary | GET | `/api/lite/system-health/summary` | query | no | static |
| src/lite/LiteHome.jsx | liteApi.activitySummary | GET | `/api/lite/system/activity-summary` | query | no | static |
| src/lite/LiteIdentity.jsx | liteApi.loginIdentity | POST | `/api/lite/identity/login` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.logoutIdentity | POST | `/api/lite/identity/logout` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.consumeOwnerClaim | POST | `/api/lite/identity/owner-claim/consume` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.ownerClaimPasskeyOptions | POST | `/api/lite/identity/owner-claim/passkey/options` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.verifyOwnerClaimPasskey | POST | `/api/lite/identity/owner-claim/passkey/verify` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.ownerClaimStatus | GET | `/api/lite/identity/owner-claim/status` | query | no | static |
| src/lite/LiteIdentity.jsx | liteApi.passkeyRegistrationOptions | POST | `/api/lite/identity/passkeys/registration/options` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.verifyPasskeyRegistration | POST | `/api/lite/identity/passkeys/registration/verify` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.revokeIdentityPasskey | GET | `/api/lite/identity/passkeys/{param}` | query | no | dynamic |
| src/lite/LiteIdentity.jsx | liteApi.renameIdentityPasskey | PUT | `/api/lite/identity/passkeys/{param}` | mutation | no | dynamic |
| src/lite/LiteIdentity.jsx | liteApi.changeIdentityPassword | POST | `/api/lite/identity/password` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.recoverIdentity | POST | `/api/lite/identity/recover` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.regenerateIdentityRecovery | POST | `/api/lite/identity/recovery/regenerate` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.revokeOtherIdentitySessions | POST | `/api/lite/identity/sessions/revoke-others` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.revokeIdentitySession | GET | `/api/lite/identity/sessions/{param}` | query | no | dynamic |
| src/lite/LiteIdentity.jsx | liteApi.setupIdentity | POST | `/api/lite/identity/setup` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.passkeyStepUpOptions | POST | `/api/lite/identity/step-up/options` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.verifyPasskeyStepUp | POST | `/api/lite/identity/step-up/verify` | mutation | no | static |
| src/lite/LiteIdentity.jsx | liteApi.approveOwnerClientPairing | POST | `/api/lite/owner-operations/clients/pairings/{param}/approve` | mutation | no | dynamic |
| src/lite/LiteIdentity.jsx | liteApi.rejectOwnerClientPairing | POST | `/api/lite/owner-operations/clients/pairings/{param}/reject` | mutation | no | dynamic |
| src/lite/LiteIdentity.jsx | liteApi.revokeOwnerOperationClient | POST | `/api/lite/owner-operations/clients/{param}/revoke` | mutation | no | dynamic |
| src/lite/LiteIdentity.jsx | liteApi.approveOwnerOperation | POST | `/api/lite/owner-operations/pending/{param}/approve` | mutation | no | dynamic |
| src/lite/LiteIdentity.jsx | liteApi.rejectOwnerOperation | POST | `/api/lite/owner-operations/pending/{param}/reject` | mutation | no | dynamic |
| src/lite/LiteIdentityEnterprise.jsx | liteApi.passkeyStepUpOptions | POST | `/api/lite/identity/step-up/options` | mutation | no | static |
| src/lite/LiteIdentityEnterprise.jsx | liteApi.verifyPasskeyStepUp | POST | `/api/lite/identity/step-up/verify` | mutation | no | static |
| src/lite/LiteRecovery.jsx | liteApi.backupApp | POST | `/api/lite/apps/{param}/backup` | mutation | no | dynamic |
| src/lite/LiteRecovery.jsx | liteApi.recoveryApps | GET | `/api/lite/recovery/apps` | query | no | static |
| src/lite/LiteRecovery.jsx | liteApi.backupNow | POST | `/api/lite/recovery/backup` | mutation | no | static |
| src/lite/LiteRecovery.jsx | liteApi.verifyBackup | POST | `/api/lite/recovery/backups/{param}/verify` | mutation | no | dynamic |
| src/lite/LiteRecovery.jsx | liteApi.databaseRecovery | GET | `/api/lite/recovery/database` | query | no | static |
| src/lite/LiteRecovery.jsx | liteApi.backupDatabase | POST | `/api/lite/recovery/database/backup` | mutation | no | static |
| src/lite/LiteRecovery.jsx | liteApi.previewDatabaseRestore | POST | `/api/lite/recovery/database/backups/{param}/preview` | mutation | no | dynamic |
| src/lite/LiteRecovery.jsx | liteApi.restoreDatabase | POST | `/api/lite/recovery/database/backups/{param}/restore` | mutation | no | dynamic |
| src/lite/LiteRecovery.jsx | liteApi.verifyDatabaseBackup | POST | `/api/lite/recovery/database/backups/{param}/verify` | mutation | no | dynamic |
| src/lite/LiteRecovery.jsx | liteApi.recoveryDetails | GET | `/api/lite/recovery/details` | query | no | static |
| src/lite/LiteRecovery.jsx | liteApi.recoveryLocations | GET | `/api/lite/recovery/locations` | query | no | static |
| src/lite/LiteRecovery.jsx | liteApi.discoverRecoveryLocation | POST | `/api/lite/recovery/locations/discover` | mutation | no | static |
| src/lite/LiteRecovery.jsx | liteApi.forgetRecoveryLocation | POST | `/api/lite/recovery/locations/forget` | mutation | no | static |
| src/lite/LiteRecovery.jsx | liteApi.selectRecoveryLocation | POST | `/api/lite/recovery/locations/select` | mutation | no | static |
| src/lite/LiteRecovery.jsx | liteApi.restoreBackup | POST | `/api/lite/recovery/restore` | mutation | no | static |
| src/lite/LiteRecovery.jsx | liteApi.previewRestore | POST | `/api/lite/recovery/restore/preview` | mutation | no | static |
| src/lite/LiteRecovery.jsx | liteApi.recoverySummary | GET | `/api/lite/recovery/summary` | query | no | static |
| src/lite/LiteReleaseUpdateCard.jsx | liteApi.releaseStatus | GET | `/api/lite/release` | query | no | static |
| src/lite/LiteReleaseUpdateCard.jsx | liteApi.applyRelease | POST | `/api/lite/release/apply` | mutation | no | static |
| src/lite/LiteReleaseUpdateCard.jsx | liteApi.checkRelease | POST | `/api/lite/release/check` | mutation | no | static |
| src/lite/LiteRevisionSyncBridge.jsx | liteApi.domainRevisions | GET | `/api/lite/revisions` | query | no | static |
| src/lite/LiteRules.jsx | liteApi.passkeyStepUpOptions | POST | `/api/lite/identity/step-up/options` | mutation | no | static |
| src/lite/LiteRules.jsx | liteApi.verifyPasskeyStepUp | POST | `/api/lite/identity/step-up/verify` | mutation | no | static |
| src/lite/LiteRules.jsx | liteApi.policy | GET | `/api/lite/policy` | query | no | static |
| src/lite/LiteRules.jsx | liteApi.policyDecision | GET | `/api/lite/policy/decisions/{param}` | query | no | dynamic |
| src/lite/LiteRulesEnterprise.jsx | liteApi.fleet | GET | `/api/lite/fleet` | query | no | static |
| src/lite/LiteRulesEnterprise.jsx | liteApi.passkeyStepUpOptions | POST | `/api/lite/identity/step-up/options` | mutation | no | static |
| src/lite/LiteRulesEnterprise.jsx | liteApi.verifyPasskeyStepUp | POST | `/api/lite/identity/step-up/verify` | mutation | no | static |
| src/lite/LiteSecurity.jsx | liteApi.checkSecurityApp | POST | `/api/lite/security/apps/{param}/check` | mutation | no | dynamic |
| src/lite/LiteSecurity.jsx | liteApi.runSecurityScan | POST | `/api/lite/security/check` | mutation | no | static |
| src/lite/LiteSecurity.jsx | liteApi.securityEvidenceSummary | GET | `/api/lite/security/evidence/{param}/summary` | query | no | dynamic |
| src/lite/LiteSecurity.jsx | liteApi.securityFreshness | GET | `/api/lite/security/freshness` | query | no | static |
| src/lite/LiteSecurity.jsx | liteApi.securityHistory | GET | `/api/lite/security/history` | query | no | static |
| src/lite/LiteSecurity.jsx | liteApi.securityProfile | GET | `/api/lite/security/profiles/{param}` | query | no | dynamic |
| src/lite/LiteSecurity.jsx | liteApi.securityProgress | GET | `/api/lite/security/progress` | query | no | static |
| src/lite/LiteSecurity.jsx | liteApi.security | GET | `/api/lite/security/summary` | query | no | static |
| src/lite/LiteSecurity.jsx | liteApi.securitySummary | GET | `/api/lite/security/summary` | query | no | static |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceDrift | GET | `/api/lite/system-health/configuration-drift` | query | no | static |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceDependencies | GET | `/api/lite/system-health/dependencies` | query | no | static |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceHistory | GET | `/api/lite/system-health/history` | query | no | static |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceIncidents | GET | `/api/lite/system-health/incidents` | query | no | static |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceIncident | GET | `/api/lite/system-health/incidents/{param}` | query | no | dynamic |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceDecisions | GET | `/api/lite/system-health/incidents/{param}/decisions` | query | no | dynamic |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceDiagnose | POST | `/api/lite/system-health/incidents/{param}/diagnose` | mutation | no | dynamic |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligencePreflight | POST | `/api/lite/system-health/incidents/{param}/preflight` | mutation | no | dynamic |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceRepair | POST | `/api/lite/system-health/incidents/{param}/repair` | mutation | no | dynamic |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceInfrastructure | GET | `/api/lite/system-health/infrastructure` | query | no | static |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceKnowledge | GET | `/api/lite/system-health/intelligence` | query | no | static |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligencePolicies | GET | `/api/lite/system-health/policies` | query | no | static |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceResources | GET | `/api/lite/system-health/resources` | query | no | static |
| src/lite/LiteSystemHealth.jsx | liteApi.healthIntelligenceSummary | GET | `/api/lite/system-health/summary` | query | no | static |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.appLifecycleProfile | GET | `/api/lite/apps/lifecycle/{param}` | query | no | dynamic |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.appActions | GET | `/api/lite/apps/photoprism/actions` | query | no | static |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.photoprismStorageMappings | GET | `/api/lite/apps/photoprism/storage-mappings` | query | no | static |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.connectPhotoPrismStorage | POST | `/api/lite/apps/photoprism/storage-mappings` | mutation | no | static |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.photoprismStoragePreview | GET | `/api/lite/apps/photoprism/storage-preview` | query | no | static |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.appActions | GET | `/api/lite/apps/{param}/actions` | query | no | dynamic |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.runAppAction | POST | `/api/lite/apps/{param}/actions/{param}` | mutation | no | dynamic |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.appResource | GET | `/api/lite/apps/{param}/resource` | query | no | dynamic |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.catalog | GET | `/api/lite/catalog` | query | no | static |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.installApp | POST | `/api/lite/catalog/install` | mutation | no | static |
| src/lite/catalog/AppCatalogScreen.jsx | liteApi.mediaBackup | GET | `/api/lite/media-backup` | query | no | static |
| src/lite/components/SystemHealthOwnerControls.jsx | liteApi.healthAutomaticPolicy | PUT | `/api/lite/system-health/automatic-policy` | mutation | no | static |
| src/lite/components/SystemHealthOwnerControls.jsx | liteApi.healthDiagnosticExport | POST | `/api/lite/system-health/diagnostic-export` | mutation | no | static |
| src/lite/components/SystemHealthOwnerControls.jsx | liteApi.healthMaintenanceHistory | GET | `/api/lite/system-health/maintenance` | query | no | static |
| src/lite/components/SystemHealthOwnerControls.jsx | liteApi.healthCancelMaintenance | POST | `/api/lite/system-health/maintenance` | mutation | no | static |
| src/lite/components/SystemHealthOwnerControls.jsx | liteApi.healthMaintenanceRequest | POST | `/api/lite/system-health/maintenance` | mutation | no | static |
| src/lite/components/SystemHealthOwnerControls.jsx | liteApi.healthResolveMaintenance | POST | `/api/lite/system-health/maintenance` | mutation | no | static |
| src/lite/components/SystemHealthOwnerControls.jsx | liteApi.healthPreferences | PUT | `/api/lite/system-health/preferences` | mutation | no | static |
| src/lite/components/SystemHealthOwnerControls.jsx | liteApi.healthCancelRecovery | POST | `/api/lite/system-health/recovery-requests/{param}/cancel` | mutation | no | dynamic |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.passkeyStepUpOptions | POST | `/api/lite/identity/step-up/options` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.verifyPasskeyStepUp | POST | `/api/lite/identity/step-up/verify` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleIssueBoundary | POST | `/api/lite/lifecycle/boundary` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleReviewBoundary | POST | `/api/lite/lifecycle/boundary/review` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleRevokeBoundary | POST | `/api/lite/lifecycle/boundary/revoke` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleRecordCandidateConsent | POST | `/api/lite/lifecycle/candidate/consent` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleReviewCandidateConsent | POST | `/api/lite/lifecycle/candidate/consent/review` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleRevokeCandidateConsent | POST | `/api/lite/lifecycle/candidate/consent/revoke` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleActivateCapability | POST | `/api/lite/lifecycle/capability/activation` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleReviewCapabilityActivation | POST | `/api/lite/lifecycle/capability/activation/review` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleRevokeCapability | POST | `/api/lite/lifecycle/capability/activation/revoke` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleAdmitPolicyExecution | POST | `/api/lite/lifecycle/policy/execution` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleReviewPolicyExecution | POST | `/api/lite/lifecycle/policy/execution/review` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleRevokePolicyExecution | POST | `/api/lite/lifecycle/policy/execution/revoke` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecyclePreference | PUT | `/api/lite/lifecycle/preferences` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleReviewPreference | POST | `/api/lite/lifecycle/preferences/review` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleAdmitReleasePreparation | POST | `/api/lite/lifecycle/release/preparation` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleReviewReleasePreparation | POST | `/api/lite/lifecycle/release/preparation/review` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleRevokeReleasePreparation | POST | `/api/lite/lifecycle/release/preparation/revoke` | mutation | no | static |
| src/lite/components/TrustedLifecyclePanel.jsx | liteApi.lifecycleSummary | GET | `/api/lite/lifecycle/summary` | query | no | static |
| src/lite/devices/DeviceDetailsLazy.jsx | liteApi.device | GET | `/api/lite/devices/{param}` | query | no | dynamic |
| src/lite/devices/DeviceDetailsLazy.jsx | liteApi.deviceHealth | GET | `/api/lite/devices/{param}/health` | query | no | dynamic |
| src/lite/devices/DeviceDetailsLazy.jsx | liteApi.deviceHealthHistory | GET | `/api/lite/devices/{param}/health/history` | query | no | dynamic |
| src/lite/devices/DeviceDetailsLazy.jsx | liteApi.deviceHistory | GET | `/api/lite/devices/{param}/history` | query | no | dynamic |
| src/lite/devices/DeviceDetailsLazy.jsx | liteApi.changeDeviceRoles | PUT | `/api/lite/fleet/devices/{param}/roles` | mutation | no | dynamic |
| src/lite/devices/DeviceModelPickerLazy.jsx | liteApi.updateDeviceDisplayModel | PUT | `/api/lite/fleet/devices/{param}/display-model` | mutation | no | dynamic |
| src/lite/devices/DevicePhotoBackup.jsx | liteApi.photoBackup | GET | `/api/lite/devices/{param}/photo-backup` | query | no | dynamic |
| src/lite/devices/DevicePhotoBackup.jsx | liteApi.startPhotoBackup | POST | `/api/lite/devices/{param}/photo-backup` | mutation | no | dynamic |
| src/lite/devices/DevicePhotoBackup.jsx | liteApi.cancelPhotoBackup | POST | `/api/lite/devices/{param}/photo-backup/cancel` | mutation | no | dynamic |
| src/lite/devices/DevicePhotoBackup.jsx | liteApi.repairPhotoBackup | POST | `/api/lite/devices/{param}/photo-backup/repair` | mutation | no | dynamic |
| src/lite/recovery/RecoveryBackupHistory.jsx | liteApi.recoveryHistory | GET | `/api/lite/recovery/backups` | query | no | static |
| src/lite/security/SecurityHistoryLazy.jsx | liteApi.securityHistory | GET | `/api/lite/security/history` | query | no | static |
| src/lite/security/securityPreload.js | liteApi.securityDetails | GET | `/api/lite/security` | query | no | static |
| src/lite/security/securityPreload.js | liteApi.securitySummary | GET | `/api/lite/security/summary` | query | no | static |
| src/mocks/deviceFactsScenarios.js | MSW handler | GET | `/api/lite/devices/:deviceId` | mock | yes | static |
| src/mocks/deviceFactsScenarios.js | MSW handler | GET | `/api/lite/devices/:deviceId/health` | mock | yes | static |
| src/mocks/deviceFactsScenarios.js | MSW handler | GET | `/api/lite/devices/:deviceId/health/history` | mock | yes | static |
| src/mocks/deviceFactsScenarios.js | MSW handler | GET | `/api/lite/devices/:deviceId/history` | mock | yes | static |
| src/mocks/deviceFactsScenarios.js | MSW handler | GET | `/api/lite/fleet` | mock | yes | static |
| src/mocks/deviceFactsScenarios.js | MSW handler | GET | `/api/lite/status` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/:appId/credentials` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/:appId/recovery` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/:appId/resource` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/example-app/actions` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/lifecycle` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/lifecycle/photoprism` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/photoprism/actions` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/apps/photoprism/actions/:actionId` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/photoprism/evidence` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/photoprism/storage-mappings` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | DELETE | `/api/lite/apps/photoprism/storage-mappings/:mappingId` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/photoprism/storage-preview` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/photoprism/update` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/photoprism/update/apply` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/apps/photoprism/update/receipts/:operationId` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/catalog` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/catalog/install` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/devices/:deviceId/photo-backup` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/devices/:deviceId/photo-backup/cancel` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/devices/:deviceId/photo-backup/repair` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/devices/:deviceId/removal-assessment` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/diagnostics/frontend-lifecycle/challenge` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/enterprise/access` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/events` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/fleet` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/fleet/add-device` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/fleet/devices/:nodeId/restart-agent` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/fleet/devices/:nodeId/roles` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | PUT | `/api/lite/fleet/devices/:nodeId/roles` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/fleet/remove-device` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/home/activity-cursor` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/home/activity-cursor/review` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/home/activity-history` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/identity` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/identity/login` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/identity/logout` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/identity/password` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/identity/recover` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | DELETE | `/api/lite/identity/recovery/regenerate` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/identity/rotate` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/identity/sessions/:sessionId` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/identity/sessions/revoke-others` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/identity/setup` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/lifecycle/preferences/review` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/lifecycle/summary` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/media-backup` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/policy` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/policy/apply` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/apps` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/apps/photoprism` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/apps/photoprism/backup` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/apps/photoprism/backup-targets` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/apps/photoprism/backup-to-target` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/apps/photoprism/restore/preview` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/backup` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/backup-targets` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/backups` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/backups/:backupId` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/backups/:backupId/verify` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/database` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/details` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/locations` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/locations/discover` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/locations/forget` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/locations/select` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/receipts/:backupId` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/restore` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/recovery/restore/preview` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/restore/previews/:previewId` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/recovery/summary` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/release` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/release/apply` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/release/check` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/revisions` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/security` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/security/apps` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/security/apps/photoprism` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/security/apps/photoprism/check` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/security/check` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/security/evidence/:runId` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/security/freshness` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/security/scan` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/security/summary` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/status` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/dependencies` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/history` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/incidents` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/incidents/:incidentId` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/incidents/:incidentId/decisions` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/system-health/incidents/:incidentId/diagnose` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/system-health/incidents/:incidentId/preflight` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/system-health/incidents/:incidentId/repair` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/infrastructure` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/intelligence` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/policies` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/repairs` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system-health/resources` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | POST | `/api/lite/system-health/summary` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system/activity-summary` | mock | yes | static |
| src/mocks/handlers.js | MSW handler | GET | `/api/lite/system/health` | mock | yes | static |
| src/mocks/identityRulesCompatibilityHandlers.js | MSW handler | GET | `/api/lite/policy/decisions/:decisionId` | mock | yes | static |
| src/mocks/identityRulesCompatibilityHandlers.js | MSW handler | GET | `/api/lite/policy/templates` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/access` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/enrollment/consume` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/enrollment/passkey/options` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/enrollment/passkey/verify` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/enrollment/status` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/identity/members` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | PUT | `/api/lite/enterprise/identity/members/:humanId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | PUT | `/api/lite/enterprise/identity/mode` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/identity/mode/preview` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/passkeys/login/options` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/passkeys/login/verify` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/identity/people` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | DELETE | `/api/lite/enterprise/identity/people/:humanId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/identity/people/:humanId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/people/:humanId/invite` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/people/:humanId/reactivate` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/people/:humanId/reset-access` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/identity/people/:humanId/suspend` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/identity/self` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/rules/activations` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/activations/:operationId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/rules/activations/:operationId/resolve` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/analysis` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/approvals` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/approvals/:approvalId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/rules/approvals/:approvalId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/decisions` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/decisions/:decisionId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/exceptions` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/rules/exceptions` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/rules/exceptions/:exceptionId/revoke` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/health` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/revisions` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/rules/revisions` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/revisions/:revisionId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/rules/rollbacks` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/enterprise/rules/simulations` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/enterprise/rules/templates` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/identity` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/logout` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/identity/owner-claim/consume` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/owner-claim/passkey/options` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/owner-claim/passkey/verify` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | GET | `/api/lite/identity/owner-claim/status` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/passkeys/:credentialId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | PUT | `/api/lite/identity/passkeys/:credentialId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/passkeys/login/options` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/passkeys/login/verify` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/passkeys/registration/options` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/passkeys/registration/verify` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | DELETE | `/api/lite/identity/recovery/regenerate` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/sessions/:sessionId` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/sessions/revoke-others` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/step-up/options` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/identity/step-up/verify` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/owner-operations/clients/:clientId/revoke` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/owner-operations/clients/pairings/:pairingId/approve` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/owner-operations/clients/pairings/:pairingId/reject` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | DELETE | `/api/lite/owner-operations/pending/:operationId/approve` | mock | yes | static |
| src/mocks/identityRulesP1Handlers.js | MSW handler | POST | `/api/lite/owner-operations/pending/:operationId/reject` | mock | yes | static |

## Unsupported frontend route references

- None

## Backend Lite routes with no detected frontend consumer

- `/api/lite/apps/lifecycle`
- `/api/lite/apps/photoprism/storage-mappings/{mapping_id}`
- `/api/lite/apps/{app_id}/backup/storage-device`
- `/api/lite/apps/{app_id}/backups/{backup_id}/receipt`
- `/api/lite/apps/{app_id}/restore/preview`
- `/api/lite/apps/{app_id}/restore/previews/{preview_id}`
- `/api/lite/apps/{app_id}/update/apply`
- `/api/lite/apps/{app_id}/update/receipts/{operation_id}`
- `/api/lite/catalog/remove`
- `/api/lite/commands/history`
- `/api/lite/devices/{node_id}/photo-backup/acceptance-fixture`
- `/api/lite/diagnostics/frontend-lifecycle`
- `/api/lite/diagnostics/frontend-lifecycle/challenge`
- `/api/lite/diagnostics/runtime/full`
- `/api/lite/enterprise/access`
- `/api/lite/enterprise/identity`
- `/api/lite/enterprise/identity/enrollment/consume`
- `/api/lite/enterprise/identity/enrollment/passkey/options`
- `/api/lite/enterprise/identity/enrollment/passkey/verify`
- `/api/lite/enterprise/identity/enrollment/status`
- `/api/lite/enterprise/identity/members`
- `/api/lite/enterprise/identity/members/{human_id}`
- `/api/lite/enterprise/identity/mode`
- `/api/lite/enterprise/identity/mode/preview`
- `/api/lite/enterprise/identity/passkeys/login/options`
- `/api/lite/enterprise/identity/passkeys/login/verify`
- `/api/lite/enterprise/identity/people`
- `/api/lite/enterprise/identity/people/{human_id}`
- `/api/lite/enterprise/identity/people/{human_id}/invite`
- `/api/lite/enterprise/identity/people/{human_id}/passkey/options`
- `/api/lite/enterprise/identity/people/{human_id}/passkey/verify`
- `/api/lite/enterprise/identity/people/{human_id}/reactivate`
- `/api/lite/enterprise/identity/people/{human_id}/reset-access`
- `/api/lite/enterprise/identity/people/{human_id}/suspend`
- `/api/lite/enterprise/identity/self`
- `/api/lite/enterprise/rules/activations`
- `/api/lite/enterprise/rules/activations/{operation_id}`
- `/api/lite/enterprise/rules/activations/{operation_id}/resolve`
- `/api/lite/enterprise/rules/analysis`
- `/api/lite/enterprise/rules/approvals`
- `/api/lite/enterprise/rules/approvals/{approval_id}`
- `/api/lite/enterprise/rules/decisions`
- `/api/lite/enterprise/rules/decisions/{decision_id}`
- `/api/lite/enterprise/rules/exceptions`
- `/api/lite/enterprise/rules/exceptions/{exception_id}/revoke`
- `/api/lite/enterprise/rules/health`
- `/api/lite/enterprise/rules/revisions`
- `/api/lite/enterprise/rules/revisions/{left_revision_id}/compare/{right_revision_id}`
- `/api/lite/enterprise/rules/revisions/{revision_id}`
- `/api/lite/enterprise/rules/rollbacks`
- `/api/lite/enterprise/rules/simulations`
- `/api/lite/enterprise/rules/source-sync`
- `/api/lite/enterprise/rules/source-sync/status`
- `/api/lite/enterprise/rules/templates`
- `/api/lite/events`
- `/api/lite/fleet/agent/bootstrap-blocked`
- `/api/lite/fleet/agent/bootstrap.env`
- `/api/lite/fleet/agent/bootstrap.sh`
- `/api/lite/fleet/devices/{device_id}/recovery-history`
- `/api/lite/fleet/health-summary`
- `/api/lite/fleet/invites/latest`
- `/api/lite/fleet/invites/{invite_id}/revoke`
- `/api/lite/harness/bootstrap/challenge`
- `/api/lite/harness/bootstrap/complete`
- `/api/lite/harness/bootstrap/grants`
- `/api/lite/harness/browser/bridge`
- `/api/lite/harness/capabilities`
- `/api/lite/harness/challenge`
- `/api/lite/harness/principal/revoke`
- `/api/lite/harness/principals`
- `/api/lite/harness/principals/{principal_id}`
- `/api/lite/harness/principals/{principal_id}/revoke`
- `/api/lite/harness/qualification/enroll`
- `/api/lite/harness/recovery/authorize`
- `/api/lite/harness/security-assurance/capabilities`
- `/api/lite/harness/security-assurance/faults`
- `/api/lite/harness/security-assurance/faults/{fault_id}`
- `/api/lite/harness/security-assurance/policy-sync`
- `/api/lite/harness/security-assurance/policy-sync/status`
- `/api/lite/harness/security-assurance/preflight`
- `/api/lite/harness/security-assurance/runs`
- `/api/lite/harness/security-assurance/runs/{run_id}`
- `/api/lite/harness/security-assurance/runs/{run_id}/cancel`
- `/api/lite/harness/security-assurance/runs/{run_id}/events`
- `/api/lite/harness/security-assurance/runs/{run_id}/findings`
- `/api/lite/harness/security-assurance/runs/{run_id}/report`
- `/api/lite/harness/security-assurance/runs/{run_id}/resume`
- `/api/lite/harness/security-assurance/suites`
- `/api/lite/harness/session`
- `/api/lite/harness/session/{session_id}`
- `/api/lite/harness/status`
- `/api/lite/identity`
- `/api/lite/identity/owner-claim`
- `/api/lite/identity/passkeys/login/options`
- `/api/lite/identity/passkeys/login/verify`
- `/api/lite/identity/rotate`
- `/api/lite/lifecycle/release/qualification/preparation`
- `/api/lite/owner-operations/client-pairings`
- `/api/lite/owner-operations/client-pairings/cancel-challenge`
- `/api/lite/owner-operations/client-pairings/challenge`
- `/api/lite/owner-operations/client-pairings/observer-challenge`
- `/api/lite/owner-operations/client-pairings/{pairing_id}`
- `/api/lite/owner-operations/client-pairings/{pairing_id}/cancel`
- `/api/lite/owner-operations/clients`
- `/api/lite/owner-operations/clients/challenge`
- `/api/lite/owner-operations/observer-challenge`
- `/api/lite/owner-operations/pending`
- `/api/lite/owner-operations/request-challenge`
- `/api/lite/owner-operations/requests`
- `/api/lite/owner-operations/{operation_id}`
- `/api/lite/owner-operations/{operation_id}/cancel`
- `/api/lite/policy/apply`
- `/api/lite/policy/templates`
- `/api/lite/recovery`
- `/api/lite/recovery/apps/{app_id}`
- `/api/lite/recovery/apps/{app_id}/backup`
- `/api/lite/recovery/apps/{app_id}/backup-targets`
- `/api/lite/recovery/apps/{app_id}/backup-to-target`
- `/api/lite/recovery/apps/{app_id}/restore`
- `/api/lite/recovery/apps/{app_id}/restore/preview`
- `/api/lite/recovery/backup-targets`
- `/api/lite/recovery/backups/{backup_id}`
- `/api/lite/recovery/database/backups`
- `/api/lite/recovery/database/backups/{backup_id}`
- `/api/lite/recovery/database/restore/previews/{preview_id}`
- `/api/lite/recovery/database/restore/{restore_id}`
- `/api/lite/recovery/maintenance`
- `/api/lite/recovery/maintenance/checkpoint`
- `/api/lite/recovery/maintenance/retention`
- `/api/lite/recovery/operations`
- `/api/lite/recovery/receipts/{backup_id}`
- `/api/lite/recovery/restore/checkpoints/{checkpoint_id}`
- `/api/lite/recovery/restore/previews/{preview_id}`
- `/api/lite/recovery/restore/runs/{restore_id}`
- `/api/lite/remote-access/readiness`
- `/api/lite/runtime`
- `/api/lite/security/apps`
- `/api/lite/security/apps/{app_id}`
- `/api/lite/security/details/{run_id}`
- `/api/lite/security/events`
- `/api/lite/security/evidence/{run_id}`
- `/api/lite/security/runs/{run_id}`
- `/api/lite/security/scan`
- `/api/lite/system-health/apps/{app_id}`
- `/api/lite/system-health/maintenance/{command_id}/cancel`
- `/api/lite/system-health/maintenance/{command_id}/resolve`
- `/api/lite/system-health/repairs`
- `/api/lite/system/agent`
- `/api/lite/system/health`
- `/api/lite/system/nats-readiness`
- `/api/lite/system/processes`
- `/api/lite/system/sqlite-health`
- `/api/lite/system/storage-pressure`
- `/api/lite/system/supervisor`
- `/api/lite/system/telemetry-thresholds`
