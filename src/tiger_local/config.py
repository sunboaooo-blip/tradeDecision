from __future__ import annotations

import os
from pathlib import Path
from pydantic import BaseModel, Field
from dotenv import load_dotenv


class Settings(BaseModel):
    tiger_env: str = Field(default="paper")
    tiger_read_only: bool = Field(default=True)
    tiger_props_path: str | None = None
    tiger_id: str | None = None
    tiger_account: str | None = None
    tiger_private_key_path: str | None = None
    tiger_secret_key: str | None = None
    local_data_dir: Path = Path("data/local_cache")
    local_log_dir: Path = Path("logs")
    nas_investment_root: Path | None = None
    sa_weekly_report_path: Path | None = None
    options_flow_source_url: str | None = None

    @property
    def portfolio_snapshot_dir(self) -> Path:
        return self.local_data_dir

    @property
    def audit_log_path(self) -> Path:
        return self.local_log_dir / "audit_log.jsonl"

    @property
    def nas_snapshot_dir(self) -> Path | None:
        if not self.nas_investment_root:
            return None
        return self.nas_investment_root / "portfolio_snapshots"

    @property
    def nas_audit_dir(self) -> Path | None:
        if not self.nas_investment_root:
            return None
        return self.nas_investment_root / "audit_logs"

    @property
    def research_signal_dir(self) -> Path:
        return self.local_data_dir / "research_signals"

    @property
    def research_candidate_dir(self) -> Path:
        return self.local_data_dir / "research_candidates"

    @property
    def nas_processed_dir(self) -> Path | None:
        if not self.nas_investment_root:
            return None
        return self.nas_investment_root / "processed"

    @property
    def nas_research_notes_dir(self) -> Path | None:
        if not self.nas_investment_root:
            return None
        return self.nas_investment_root / "research_notes"


def _none_if_blank(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


def load_settings(env_file: str | Path = ".env") -> Settings:
    load_dotenv(env_file)
    nas_root = _none_if_blank(os.getenv("NAS_INVESTMENT_ROOT"))
    sa_report = _none_if_blank(os.getenv("SA_WEEKLY_REPORT_PATH"))
    return Settings(
        tiger_env=os.getenv("TIGER_ENV", "paper"),
        tiger_read_only=os.getenv("TIGER_READ_ONLY", "true").lower() in {"1", "true", "yes", "on"},
        tiger_props_path=_none_if_blank(os.getenv("TIGER_PROPS_PATH")),
        tiger_id=_none_if_blank(os.getenv("TIGER_ID")),
        tiger_account=_none_if_blank(os.getenv("TIGER_ACCOUNT")),
        tiger_private_key_path=_none_if_blank(os.getenv("TIGER_PRIVATE_KEY_PATH")),
        tiger_secret_key=_none_if_blank(os.getenv("TIGER_SECRET_KEY")),
        local_data_dir=Path(os.getenv("LOCAL_DATA_DIR", "data/local_cache")),
        local_log_dir=Path(os.getenv("LOCAL_LOG_DIR", "logs")),
        nas_investment_root=Path(nas_root) if nas_root else None,
        sa_weekly_report_path=Path(sa_report) if sa_report else None,
        options_flow_source_url=_none_if_blank(os.getenv("OPTIONS_FLOW_SOURCE_URL")),
    )
