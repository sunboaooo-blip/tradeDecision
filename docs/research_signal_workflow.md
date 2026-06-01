# Research Signal Workflow

Research inputs are allowed to improve analysis, but they are not trading instructions.

Pipeline:

1. Extract SA weekly report signals into `data/local_cache/research_signals/`.
2. Extract manually exported options-flow text into the same signal schema.
3. Score signals into `data/local_cache/research_candidates/`.
4. Send candidates to the portfolio rule engine for review.
5. Generate order drafts only after portfolio rules and risk checks.
6. Execute only after exact manual confirmation in later phases.

Current sources:

- SA weekly report: `SA_WEEKLY_REPORT_PATH`
- Options-flow Discord channel: `OPTIONS_FLOW_SOURCE_URL`

Hard boundaries:

- Research signals are evidence only.
- Research candidates are not order drafts.
- Options-flow inputs are short-lived and high stale-risk by default.
- Ambiguous symbols require manual disambiguation before portfolio review.
- No source can bypass audit logging, risk checks, or confirmation gates.

