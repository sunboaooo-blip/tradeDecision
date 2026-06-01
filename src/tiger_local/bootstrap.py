from __future__ import annotations

from .audit_logger import AuditLogger
from .config import load_settings
from .redaction import account_for_audit
from .tiger_client import TigerReadOnlyClient


def build_runtime():
    settings = load_settings()
    settings.local_data_dir.mkdir(parents=True, exist_ok=True)
    settings.local_log_dir.mkdir(parents=True, exist_ok=True)
    logger = AuditLogger(settings.audit_log_path, settings.nas_audit_dir)
    client = TigerReadOnlyClient(settings)
    return settings, logger, client


def default_audit_account() -> str | None:
    settings = load_settings()
    return account_for_audit(settings.tiger_account)
