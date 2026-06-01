#!/usr/bin/env bash
set -euo pipefail

NAS_ROOT="${1:-/mnt/nas/investment}"
mkdir -p \
  "$NAS_ROOT/raw" \
  "$NAS_ROOT/processed" \
  "$NAS_ROOT/portfolio_snapshots" \
  "$NAS_ROOT/order_drafts" \
  "$NAS_ROOT/executed_orders" \
  "$NAS_ROOT/audit_logs" \
  "$NAS_ROOT/reports" \
  "$NAS_ROOT/research_notes"

echo "Created NAS investment directories under $NAS_ROOT"
