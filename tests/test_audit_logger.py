from tiger_local.audit_logger import AuditLogger


def test_audit_logger_appends_jsonl(tmp_path):
    log_path = tmp_path / "audit_log.jsonl"
    logger = AuditLogger(log_path)
    logger.append(actor="system", action="test", input={}, output={"ok": True})
    content = log_path.read_text(encoding="utf-8")
    assert "\"action\": \"test\"" in content
    assert "\"broker\": \"tiger\"" in content
    assert content.endswith("\n")
