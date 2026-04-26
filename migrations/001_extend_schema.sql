-- Federation Layer Schema Extension v1.0
-- Adds federation message bus, health metrics, skill registry, agent directory

-- Enable WAL mode for concurrent readers + single writer
PRAGMA journal_mode=WAL;

-- Federation Messages Table
-- Stores all cross-system messages with TTL
CREATE TABLE IF NOT EXISTS federation_messages (
    id TEXT PRIMARY KEY,
    version TEXT NOT NULL DEFAULT '1.0',
    timestamp TEXT NOT NULL DEFAULT (datetime('now')),
    source_system TEXT NOT NULL CHECK(source_system IN ('openclaw', 'claude_code', 'hermes')),
    source_agent TEXT NOT NULL,
    target_system TEXT NOT NULL CHECK(target_system IN ('openclaw', 'claude_code', 'hermes', '*')),
    target_agent TEXT NOT NULL,
    task_type TEXT NOT NULL CHECK(task_type IN ('code_review', 'tdd', 'research', 'deploy', 'message', 'handoff', 'health_report', 'skill_query', 'error')),
    task_payload TEXT NOT NULL, -- JSON
    task_priority TEXT NOT NULL DEFAULT 'medium' CHECK(task_priority IN ('high', 'medium', 'low')),
    callback_id TEXT, -- References original message ID for responses
    error_code TEXT,
    error_message TEXT,
    error_stack TEXT,
    error_retryable INTEGER DEFAULT 0,
    verification_required INTEGER DEFAULT 0,
    verification_status TEXT DEFAULT 'pending' CHECK(verification_status IN ('pending', 'verified', 'failed')),
    verification_evidence TEXT, -- JSON array
    sender_load REAL DEFAULT 0.0,
    sender_status TEXT DEFAULT 'active' CHECK(sender_status IN ('active', 'idle', 'busy', 'error')),
    acked INTEGER DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    FOREIGN KEY (callback_id) REFERENCES federation_messages(id)
);

-- Indexes for federation_messages
CREATE INDEX IF NOT EXISTS idx_fm_source ON federation_messages(source_system, source_agent);
CREATE INDEX IF NOT EXISTS idx_fm_target ON federation_messages(target_system, target_agent);
CREATE INDEX IF NOT EXISTS idx_fm_timestamp ON federation_messages(timestamp);
CREATE INDEX IF NOT EXISTS idx_fm_task_type ON federation_messages(task_type);
CREATE INDEX IF NOT EXISTS idx_fm_callback ON federation_messages(callback_id);
CREATE INDEX IF NOT EXISTS idx_fm_acked ON federation_messages(acked);

-- Health Metrics Table
-- Stores per-system health snapshots
CREATE TABLE IF NOT EXISTS health_metrics (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    system TEXT NOT NULL CHECK(system IN ('openclaw', 'claude_code', 'hermes')),
    agent TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    metric_value REAL NOT NULL,
    metric_unit TEXT,
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'idle', 'busy', 'error')),
    load REAL DEFAULT 0.0,
    recorded_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Indexes for health_metrics
CREATE INDEX IF NOT EXISTS idx_hm_system ON health_metrics(system, agent);
CREATE INDEX IF NOT EXISTS idx_hm_recorded ON health_metrics(recorded_at);

-- Skill Index Table
-- Portable skill registry across all systems
CREATE TABLE IF NOT EXISTS skill_index (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    version TEXT NOT NULL,
    description TEXT NOT NULL,
    category TEXT NOT NULL CHECK(category IN ('code_review', 'tdd', 'research', 'deployment', 'messaging', 'memory', 'automation', 'other')),
    platforms TEXT NOT NULL, -- JSON array: ['openclaw', 'claude_code', 'hermes', 'all']
    required_capabilities TEXT NOT NULL, -- JSON array
    trigger_type TEXT DEFAULT 'explicit' CHECK(trigger_type IN ('event', 'pattern', 'explicit')),
    trigger_pattern TEXT,
    trigger_event TEXT,
    actions TEXT NOT NULL, -- JSON array of {name, implementation}
    author TEXT,
    tags TEXT, -- JSON array
    confidence REAL DEFAULT 0.5,
    source_system TEXT,
    source_path TEXT,
    installed_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Indexes for skill_index
CREATE INDEX IF NOT EXISTS idx_si_category ON skill_index(category);
CREATE INDEX IF NOT EXISTS idx_si_platforms ON skill_index(platforms);
CREATE INDEX IF NOT EXISTS idx_si_name ON skill_index(name);

-- Agent Registry Table
-- Cross-system agent directory
CREATE TABLE IF NOT EXISTS agent_registry (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    system TEXT NOT NULL CHECK(system IN ('openclaw', 'claude_code', 'hermes')),
    agent_name TEXT NOT NULL,
    capabilities TEXT NOT NULL, -- JSON array of capability strings
    status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active', 'idle', 'busy', 'error', 'offline')),
    last_seen TEXT NOT NULL DEFAULT (datetime('now')),
    metadata TEXT, -- JSON for additional info
    UNIQUE(system, agent_name)
);

-- Indexes for agent_registry
CREATE INDEX IF NOT EXISTS idx_ar_system ON agent_registry(system);
CREATE INDEX IF NOT EXISTS idx_ar_status ON agent_registry(status);

-- Signal Files Table
-- Tracks signal files for notification without polling
CREATE TABLE IF NOT EXISTS signal_files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    signal_path TEXT NOT NULL UNIQUE,
    target_system TEXT NOT NULL,
    target_agent TEXT NOT NULL DEFAULT '*',
    message_id TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    processed_at TEXT
);

-- Indexes for signal_files
CREATE INDEX IF NOT EXISTS idx_sf_target ON signal_files(target_system, target_agent);
CREATE INDEX IF NOT EXISTS idx_sf_created ON signal_files(created_at);

-- TTL Cleanup Trigger for federation_messages (1 hour TTL)
CREATE TRIGGER IF NOT EXISTS cleanup_federation_messages
AFTER INSERT ON federation_messages
BEGIN
    DELETE FROM federation_messages
    WHERE created_at < datetime('now', '-1 hour')
    AND acked = 1;
END;

-- TTL Cleanup Trigger for signal_files (5 minute TTL)
CREATE TRIGGER IF NOT EXISTS cleanup_signal_files
AFTER INSERT ON signal_files
BEGIN
    DELETE FROM signal_files
    WHERE created_at < datetime('now', '-5 minutes');
END;

-- TTL Cleanup Trigger for health_metrics (7 day retention)
CREATE TRIGGER IF NOT EXISTS cleanup_health_metrics
AFTER INSERT ON health_metrics
BEGIN
    DELETE FROM health_metrics
    WHERE recorded_at < datetime('now', '-7 days');
END;

-- Version tracking
CREATE TABLE IF NOT EXISTS schema_version (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT (datetime('now'))
);
INSERT OR REPLACE INTO schema_version (version) VALUES ('1.0');
