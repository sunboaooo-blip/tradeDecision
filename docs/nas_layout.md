# NAS Layout

The NAS stores durable investment records. It should not run trading logic.

Required tree under `NAS_INVESTMENT_ROOT`:

```text
investment/
  raw/
  processed/
  portfolio_snapshots/
  order_drafts/
  executed_orders/
  audit_logs/
  reports/
  research_notes/
```

Audit rule:

- Every important action appends to local `logs/audit_log.jsonl`.
- When `NAS_INVESTMENT_ROOT` is configured, the same event is appended to
  `investment/audit_logs/audit_log.jsonl`.
- Future submitted orders and fills must write both audit events and executed
  order records before any report generation.

Directory setup:

```powershell
python scripts/init_nas_dirs.py
```

This command requires `NAS_INVESTMENT_ROOT` to point at a mounted SMB path,
mapped drive, or other local filesystem path visible to Windows.

