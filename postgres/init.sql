-- Project 13: n8n Docker & Kubernetes Status Monitor Schema (v1.0.0)

CREATE TABLE IF NOT EXISTS workload_health_samples (
    id BIGSERIAL PRIMARY KEY,
    poll_cycle_id TEXT NOT NULL,
    sampled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    platform TEXT NOT NULL CHECK (platform IN ('docker', 'kubernetes')),
    workload_name TEXT NOT NULL,
    workload_id TEXT NOT NULL,
    namespace TEXT NOT NULL DEFAULT 'default',
    raw_state TEXT NOT NULL,
    health_status TEXT NOT NULL,
    normalized_status TEXT NOT NULL CHECK (
        normalized_status IN ('healthy', 'degraded', 'crashed', 'unhealthy', 'quarantined')
    ),
    fault_class TEXT NOT NULL DEFAULT 'none',
    restart_count INTEGER NOT NULL DEFAULT 0,
    api_latency_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
    e2e_latency_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
    pg_insert_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
    details_json JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_whs_sampled_at ON workload_health_samples (sampled_at DESC);
CREATE INDEX IF NOT EXISTS idx_whs_workload_time ON workload_health_samples (workload_name, sampled_at DESC);
CREATE INDEX IF NOT EXISTS idx_whs_platform_status ON workload_health_samples (platform, normalized_status);

CREATE TABLE IF NOT EXISTS workload_state (
    workload_name TEXT PRIMARY KEY,
    platform TEXT NOT NULL CHECK (platform IN ('docker', 'kubernetes')),
    namespace TEXT NOT NULL DEFAULT 'default',
    status TEXT NOT NULL DEFAULT 'healthy',
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    quarantined BOOLEAN NOT NULL DEFAULT FALSE,
    quarantined_at TIMESTAMPTZ,
    last_fault_class TEXT NOT NULL DEFAULT 'none',
    last_alert_at TIMESTAMPTZ,
    last_restart_at TIMESTAMPTZ,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    active_incident_id TEXT,
    incident_acked BOOLEAN NOT NULL DEFAULT FALSE,
    acked_by TEXT,
    acked_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS restart_audit_log (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    platform TEXT NOT NULL CHECK (platform IN ('docker', 'kubernetes')),
    workload_name TEXT NOT NULL,
    workload_id TEXT NOT NULL DEFAULT '',
    trigger_source TEXT NOT NULL CHECK (trigger_source IN ('auto', 'manual', 'system')),
    action TEXT NOT NULL CHECK (
        action IN (
            'auto_restarted',
            'circuit_breaker_tripped',
            'manual_restart',
            'unquarantine',
            'ack',
            'recovered'
        )
    ),
    fault_class TEXT NOT NULL DEFAULT 'none',
    restarts_in_window INTEGER NOT NULL DEFAULT 0,
    max_restarts INTEGER NOT NULL DEFAULT 3,
    success BOOLEAN NOT NULL DEFAULT TRUE,
    recovery_ms DOUBLE PRECISION NOT NULL DEFAULT 0,
    detail TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_ral_created_at ON restart_audit_log (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_ral_workload_window ON restart_audit_log (workload_name, action, created_at DESC);

CREATE TABLE IF NOT EXISTS alert_events (
    id BIGSERIAL PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    platform TEXT NOT NULL,
    workload_name TEXT NOT NULL,
    severity TEXT NOT NULL CHECK (severity IN ('info', 'warning', 'critical')),
    action TEXT NOT NULL,
    fault_class TEXT NOT NULL DEFAULT 'none',
    message TEXT NOT NULL,
    hmac_verified BOOLEAN NOT NULL DEFAULT FALSE,
    payload_json JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_ae_created_at ON alert_events (created_at DESC);

CREATE TABLE IF NOT EXISTS watchdog_runs (
    id BIGSERIAL PRIMARY KEY,
    checked_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    docker_proxy_ok BOOLEAN NOT NULL,
    k8s_api_ok BOOLEAN NOT NULL,
    alert_sink_ok BOOLEAN NOT NULL,
    alert_sink_status_code INTEGER NOT NULL DEFAULT 0,
    collector_fresh_ok BOOLEAN NOT NULL,
    collector_age_sec DOUBLE PRECISION NOT NULL DEFAULT 0,
    pruned_rows INTEGER NOT NULL DEFAULT 0,
    overall_status TEXT NOT NULL CHECK (overall_status IN ('ok', 'degraded', 'critical')),
    details_json JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_wd_checked_at ON watchdog_runs (checked_at DESC);

-- Seed initial state rows for the 6 monitored workloads
INSERT INTO workload_state (workload_name, platform, namespace, status)
VALUES
    ('dkmon-web-01', 'docker', 'docker-local', 'healthy'),
    ('dkmon-worker-02', 'docker', 'docker-local', 'healthy'),
    ('dkmon-cache-03', 'docker', 'docker-local', 'healthy'),
    ('k8s-checkout-api', 'kubernetes', 'production', 'healthy'),
    ('k8s-payments-worker', 'kubernetes', 'production', 'healthy'),
    ('k8s-search-indexer', 'kubernetes', 'production', 'healthy')
ON CONFLICT (workload_name) DO NOTHING;
