# Auditing t3ctl usage to find what to fix

## Method

1. Source: the Hermes session DB (`state.db` in the Hermes home, opened read-only). Select
   assistant messages whose `tool_calls` JSON mentions `t3ctl`, pull each call's `command`, then
   join the matching `role='tool'` rows on `tool_call_id` for output and timestamps (latency =
   tool row ts minus assistant row ts). Cache the extracted calls in a scratch file: a kernel can
   reset between calls and lose variables.
2. Count, don't anecdote. Regex the commands for workaround shapes and the outputs for error
   strings, then sample 3-5 hits of each to confirm the cause.
3. Reproduce the top finding live before reporting it (time the failing command).
4. Diff the installed copy (`t3ctl`, `t3-mcp`, `t3-events`) against the repo's `origin/main`
   before briefing; a local checkout can lag both.

## Workaround shapes worth counting

- `show|last ... | python3/jq` extracting `latestTurn`/`turnId`/`status`.
- `for T in ...; do t3ctl ...` loops over threads.
- `timeout N t3ctl`, `| tail -c`, `| head -c`: slow or oversized output.
- `ps`/`pgrep`/`git diff` next to t3ctl: progress or background-process questions.
- Full ids typed by hand where a prefix should do.
- Scripts that match refusal text instead of exit codes.
- Copies of t3ctl under a scripts directory: a missing subcommand.

## Done in v0.8.0 (from the 27 Oct – 9 Dec 2026 audit)

Short ids for `mcp:launch:` threads (SQLite index, no full listing); `list --tag/--project/--since`;
`status` (several threads, per-thread errors, background tasks, waiting-on, stalled);
`list --active --stale`; `set-model`; exit codes + `--json-errors`; `--help` per command;
`--version`; `last` on a running turn. Not obtainable from T3: per-process CPU/PID.
