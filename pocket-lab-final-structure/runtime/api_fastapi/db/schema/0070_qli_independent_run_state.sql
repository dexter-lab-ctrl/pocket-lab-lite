-- Durable QL-I coordinator state.  This is source schema only; the
-- implementation session does not apply migrations or open an operational DB.
CREATE TABLE IF NOT EXISTS qli_qualification_runs (
    run_id TEXT PRIMARY KEY,
    schema_version TEXT NOT NULL,
    repository TEXT NOT NULL,
    branch TEXT NOT NULL,
    candidate_commit TEXT NOT NULL,
    candidate_tree TEXT NOT NULL,
    baseline_commit TEXT NOT NULL,
    workspace_identity TEXT NOT NULL,
    runtime_identity TEXT NOT NULL,
    target_identity TEXT NOT NULL,
    policy_digest TEXT NOT NULL,
    policy_revision TEXT NOT NULL,
    authority_epoch TEXT NOT NULL,
    delegation_revision TEXT NOT NULL,
    principal_identity TEXT NOT NULL,
    session_identity TEXT NOT NULL,
    grant_identity TEXT NOT NULL,
    capability TEXT NOT NULL,
    purpose TEXT NOT NULL,
    artifact_identity TEXT NOT NULL,
    artifact_digest TEXT NOT NULL,
    resource_scope_json TEXT NOT NULL DEFAULT '{}',
    trusted_key_pins_json TEXT NOT NULL DEFAULT '{}',
    expires_at TEXT NOT NULL,
    operation_id TEXT NOT NULL,
    revocation_state TEXT NOT NULL CHECK (revocation_state IN ('active','revoked')),
    stage_identity TEXT NOT NULL,
    attempt_identity TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('created','running','blocked','recovery-required','complete','failed')),
    evidence_digest TEXT,
    resource_reservation_json TEXT NOT NULL DEFAULT '{}',
    recovery_reference TEXT,
    cleanup_disposition_json TEXT NOT NULL DEFAULT '{}',
    terminal_reason TEXT NOT NULL DEFAULT '',
    terminal_history_json TEXT NOT NULL DEFAULT '[]',
    started_at TEXT NOT NULL,
    terminal_at TEXT,
    terminal_status TEXT,
    updated_at TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS qli_qualification_runs_candidate_policy
ON qli_qualification_runs(candidate_commit, candidate_tree, policy_digest)
WHERE state IN ('created','running','recovery-required');

CREATE INDEX IF NOT EXISTS qli_qualification_runs_active
ON qli_qualification_runs(state, updated_at DESC);

CREATE TABLE IF NOT EXISTS qli_stage_attempts (
    run_id TEXT NOT NULL,
    stage_identity TEXT NOT NULL,
    attempt_identity TEXT NOT NULL,
    operation_identity TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('never_started','started','observed','uncertain','reconciled')),
    binding_digest TEXT NOT NULL,
    observation_digest TEXT,
    evidence_digest TEXT,
    recovery_reference TEXT,
    started_at TEXT,
    terminal_at TEXT,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (run_id, stage_identity, attempt_identity),
    FOREIGN KEY (run_id) REFERENCES qli_qualification_runs(run_id)
);

CREATE UNIQUE INDEX IF NOT EXISTS qli_stage_attempts_single_active
ON qli_stage_attempts(run_id, stage_identity)
WHERE state IN ('started','uncertain');

CREATE TABLE IF NOT EXISTS qli_authority_operations (
    operation_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    purpose TEXT NOT NULL CHECK (purpose IN ('backend-runtime-promotion','backend-runtime-recovery','qualification-evidence')),
    binding_digest TEXT NOT NULL,
    policy_digest TEXT NOT NULL,
    authority_epoch TEXT NOT NULL,
    delegation_revision TEXT NOT NULL,
    key_role TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('issued','consumed','expired','revoked','rejected')),
    receipt_digest TEXT,
    issued_at TEXT NOT NULL,
    consumed_at TEXT,
    revoked_at TEXT,
    reason_code TEXT NOT NULL DEFAULT '',
    FOREIGN KEY (run_id) REFERENCES qli_qualification_runs(run_id)
);

CREATE INDEX IF NOT EXISTS qli_authority_operations_run
ON qli_authority_operations(run_id, issued_at DESC);
