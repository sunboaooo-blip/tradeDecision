# Safety Policy

The system starts as read-only.

Hard rules:

1. LLM agents must not call real order APIs.
2. Natural language must never directly trigger trading.
3. No market orders by default.
4. No live execution module in Phase 0 / Phase 1.
5. All important actions must append audit logs.
6. Secrets must stay outside the repo.
7. NAS stores durable records, not live trading logic.
8. Order drafts are not real orders.
9. Human confirmation must be exact-match text in later phases.
10. Execution, if ever added, must be disabled by default.
