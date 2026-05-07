# Federation Troubleshooting Guide

## Common Issues and Solutions

### Adapter Connection Problems

**Symptoms**: Adapter fails to start, connection test fails, or "ERROR: Federation connection test failed" appears in logs.

**Solutions**:
1. **Check database permissions**: Ensure the federation database (`~/.claude/session-handoff/handoff.db`) is readable/writable by the adapter process.
2. **Verify WAL mode**: Run `sqlite3 ~/.claude/session-handoff/handoff.db "PRAGMA journal_mode;"` - should return "wal".
3. **Check signals directory**: Ensure `~/.claude/federation/signals/` exists and is writable.
4. **Test manually**: Run the adapter with `--test-connection` flag to isolate connection issues.

### Message Delivery Issues

**Symptoms**: Messages are published but not received by target system.

**Solutions**:
1. **Check signal files**: Verify signal files are being created in `~/.claude/federation/signals/` when messages are published.
2. **Check polling interval**: Ensure adapters are polling frequently enough (default 30 seconds).
3. **Check target system**: Verify the target system's adapter is running and registered for the correct system/agent.
4. **Check message TTL**: Messages expire after 1 hour - ensure processing happens within this window.
5. **Check acknowledgment**: Messages must be acknowledged to be considered delivered.

### Health Reporting Problems

**Symptoms**: Health metrics not appearing in federation dashboard or showing incorrect status.

**Solutions**:
1. **Check health table**: Verify `health_metrics` table exists and has recent entries.
2. **Check adapter health method**: Ensure each adapter's `get_health()` method returns valid data.
3. **Check reporting interval**: Health is reported whenever `report_health()` is called (typically during polling loop).
4. **Check dashboard query**: Verify the health dashboard is querying the correct tables and time ranges.

### Verification System Issues

**Symptoms**: Tasks not verifying correctly, evidence not being recorded, or verification timing out prematurely.

**Solutions**:
1. **Check verification adapter**: Ensure the verification system is properly integrated into the federation message handling.
2. **Check evidence submission**: Verify evidence is being submitted with correct types and data.
3. **Check criteria matching**: Ensure verification criteria match the evidence being submitted.
4. **Check timeout settings**: Verification timeouts are typically 5 minutes - adjust if needed for longer tasks.
5. **Check database locks**: Verification uses the same database as federation - ensure no contention issues.

### Adapter-Specific Issues

#### OpenClaw Adapter
**Symptoms**: OpenClaw not receiving tasks from other systems.
**Solutions**:
- Check bridge files (`~/bridge/*.md`) are being updated correctly
- Verify OpenClaw agents are registered in the federation directory
- Check task routing logic in `_route_to_agent()` method

#### Claude Code Adapter
**Symptoms**: Claude Code not executing federated tasks.
**Solutions**:
- Check hook system integration (`pre-federation-task` and `post-federation-result` hooks)
- Verify task executor is properly connected to Claude Code's agent system
- Check skill registry integration for federated skill execution

#### Hermes Adapter
**Symptoms**: Hermes not handling federation messages correctly.
**Solutions**:
- Check message logging to `~/.hermes/federation_task_log.json`
- Verify platform routing (Discord, Telegram, etc.) is working correctly
- Check bridge file writing to `~/bridge/HERMES_FEDERATION.md`

### Performance Issues

**Symptoms**: High latency, slow message delivery, or high resource usage.

**Solutions**:
1. **Check database indexing**: Ensure proper indexes exist on `federation_messages` table.
2. **Check signal file cleanup**: Old signal files should be automatically cleaned up.
3. **Check polling frequency**: Adjust polling interval based on system load and responsiveness requirements.
4. **Check WAL mode**: Ensure database is using WAL mode for better concurrent read/write performance.
5. **Check vacuum**: Periodically run `VACUUM` on the federation database to reclaim space.

### Debugging Tips

#### Enabling Verbose Logging
Most federation components support verbose logging through environment variables or configuration:
- Set `FEDERATION_LOG_LEVEL=DEBUG` for detailed logs
- Check adapter-specific log files in `~/.claude/federation/logs/`
- Monitor systemd journal for service-specific logs: `journalctl --user -u openclaw-federation.service -f`

#### Testing Federation Connectivity
Use the built-in connection test:
```bash
# Test OpenClaw adapter
~/.claude/federation/adapters/openclaw.py --test-connection

# Test Claude Code adapter
~/.claude/federation/adapters/claude_code.py --test-connection

# Test Hermes adapter
~/.claude/federation/adapters/hermes.py --test-connection

# Test via daemon runner
~/.claude/federation/daemon_runner.py openclaw --test-connection
~/.claude/federation/daemon_runner.py claude_code --test-connection
~/.claude/federation/daemon_runner.py hermes --test-connection
```

#### Inspecting the Federation Database
```bash
# Check federation messages
sqlite3 ~/.claude/session-handoff/handoff.db "SELECT * FROM federation_messages ORDER BY timestamp DESC LIMIT 10;"

# Check health metrics
sqlite3 ~/.claude/session-handoff/handoff.db "SELECT * FROM health_metrics ORDER BY timestamp DESC LIMIT 10;"

# Check signal files tracking
sqlite3 ~/.claude/session-handoff/handoff.db "SELECT * FROM signal_files;"

# Check database schema
sqlite3 ~/.claude/session-handoff/handoff.db ".schema"
```

## Frequently Asked Questions

**Q: Do all three systems need to be running for the federation to work?**
A: No. The federation is designed for graceful degradation. If one system is down, others can still operate and will queue messages for when the system comes back online.

**Q: How secure is the federation bus?**
A: The federation bus does not implement message encryption or authentication by default. For sensitive deployments, consider:
- Running on trusted networks only
- Using firewall rules to restrict access
- Implementing message signing at the application level
- Ensuring no secrets are included in task payloads (see PROTOCOL.md Security Considerations)

**Q: Can I customize the message envelope format?**
A: The message envelope format is standardized across all systems for interoperability. Custom fields should be added within the `task_payload` or `metadata` sections rather than changing the core envelope structure.

**Q: What happens if the federation database becomes corrupted?**
A: The federation uses SQLite with WAL mode which provides good crash resistance. In case of corruption:
1. Stop all federation adapters
2. Backup the corrupted database
3. Attempt recovery with `sqlite3 <db> ".recover"`
4. If recovery fails, the database will be re-initialized on next adapter startup (message history will be lost)

**Q: How do I upgrade the federation system?**
A: Since the federation is designed to be backward-compatible within major versions:
1. Stop all federation adapters
2. Pull latest code changes
3. Run any new database migrations (check `migrations/` directory)
4. Restart adapters
5. The system will automatically handle schema upgrades

## Getting Help

If you encounter issues not covered in this guide:
1. Check the logs for each adapter/service
2. Run connection tests on each adapter
3. Verify database schema and integrity
4. Consult the [PROTOCOL.md](PROTOCOL.md) for detailed specifications
5. Review the implementation plans in `/plans/federation-multi-agent-system-v2.md`