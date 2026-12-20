# Verified (t3ctl, t3) pairs

Since v0.6.0 t3ctl drives t3 through its orchestration MCP endpoint (`POST
/mcp`, the tools t3's own agents use). What MCP does not offer still uses t3's
internal orchestration API — HTTP reads under `/api/orchestration/*` and
Effect-RPC commands over `/ws` — and, for `t3-events managed`, t3's SQLite
schema; neither is a public contract. Both are listed under "Dependencies"
below and probed by `t3ctl contract-check`. Add a row whenever `t3ctl
contract-check` and `t3ctl selftest` pass on a new t3 version; the procedure
for re-extracting the internal contracts after a break is
`t3-hermes-control.md` §4.

| t3ctl | t3 (`T3_VERSION`) | hermes-agent | verified | notes |
|---|---|---|---|---|
| v0.1.0 | 0.0.39-nightly.20260904.1280 | v0.21.0 (2026.8.31) | 2026-09-08 | selftest: PONG 9 s, callback auto-approved ~20 s; search OK; WebSocket ticket param is `wsTicket` |
| v0.1.0 | 0.0.41-nightly.20260911.1533 | v0.21.0 (2026.8.31) | 2026-09-11 | list/search OK; probe thread's callback (`Bash: t3-notify …` detail) auto-approved unattended within one 15 s cycle. `selftest` itself reported FAILED spuriously: the model ran the callback during the PONG leg with a `;` in its summary, which the approver refuses by design. Installing this nightly needs `npm_config_legacy_peer_deps=true` (npm loops on its effect peer pins) |
| v0.2.0 | 0.0.41-nightly.20260914.1700 | v0.21.2 (2026.9.11) | 2026-09-14 | `contract-check` ok (`dbSchemaChecked` true, 2 projects / 206 threads); `selftest` now passes clean — PONG 9 s, callback approved unattended in 18 s, probe deleted. The 2026-09-11 spurious FAILED is gone: selftest tolerates a callback made during the PONG leg. `legacy_peer_deps` still required to install the nightly |
| v0.3.0 | 0.0.46-nightly.20261003.2623 | v0.21.5 (2026.9.24) | 2026-10-03 | First orchestration V2 build: commands over `/ws` RPC, reads with `x-t3-orchestration-protocol: 2`. `contract-check` ok (`rpc` + `dbSchemaChecked`, 2 projects / 322 threads); live `selftest` PONG 13 s, callback approved unattended in 21 s (codex, `bash -lc` wrapper); claude verified on a scratch server (PONG 10 s, callback 11 s, chained callback left for a human). V1 threads import without runs, so they list as `turn: none` until their next message. V2 records an interrupted claude run as `completed` |
| v0.3.0 | 0.0.46-nightly.20261014.3118 | v0.21.6 | 2026-10-14 | `contract-check` ok (`rpc` + `dbSchemaChecked`, 2 projects / 598 threads); `selftest` ok — PONG 72 s, callback approved unattended at 99 s (slow first turn right after the restart), probe deleted. Server took ~45 s to listen after restart |
| v0.4.0 | 0.0.46-nightly.20261014.3118 | v0.21.6 | 2026-10-14 | `contract-check` ok; `last` and a stale `say --expect-turn` refusal checked on a live thread; `selftest` ok with `T3CTL_DEFAULT_MODE=full-access` on the box (probe forced to approval-required) — PONG 101 s, callback approved unattended at 154 s, probe deleted |
| v0.5.0 | 0.0.46-nightly.20261014.3118 | v0.21.6 (2026.9.24) | 2026-10-19 | `contract-check` ok (`rpc` + `dbSchemaChecked`, 3 projects / 904 threads). `list` default changed to the inbox: bare `list` 68 rows vs 904 for `--unarchived`/`--all`, `--active` 4, on the live box. Also merges the persistent-webhook-origins event relay (`T3CTL_EVENTS_ORIGINS`, PR #3) that Kosmi's vendored copy was already pinned to. Suite: 18 smoke checks + 27 unit tests pass |
| v0.5.0 | 0.1.1-nightly.20261020.3411 | v0.22.2 | 2026-10-20 | `contract-check` ok (`rpc` + `dbSchemaChecked`, 4 projects / 1014 threads); `selftest` ok — PONG 18 s, callback approved unattended at 33 s, probe deleted. Still protocol 2, same V2 tables/command names. From 0.1.x the npm `t3` package is a launcher that downloads the release binary to `~/.t3/runtime/versions/<ver>/t3`. Migrations 63–66 (incl. DropUnusedV1Projections) |
| v0.5.0 | 0.1.6-nightly.20261030.3917 | v0.22.2 | 2026-10-30 | `contract-check` ok (`rpc` + `dbSchemaChecked`, 4 projects / 1484 threads); `selftest` ok — PONG 24 s, callback approved unattended at 42 s, probe deleted. Still protocol 2, same V2 tables/command names. Server took ~58 s to listen after restart |
| v0.6.0 | 0.1.6-nightly.20261030.3917 | devbox-20261028-1617-1-gbc959ca1fb | 2026-10-30 | First MCP build. `contract-check` ok: all 11 MCP tools t3ctl calls present (66 served, protocol `2025-06-18`), OAuth metadata, `rpc` + `dbSchemaChecked` (4 projects / 1505 threads). `selftest` on the MCP path ok — PONG 18 s, callback approved unattended 16 s, probe deleted. Live round trip `new` → `watch` → `last` → `say --expect-turn` → `watch`, stale `--expect-turn` refused, `answer` on a thread that asked through AskUserQuestion, `settle`/`unsettle`, `interrupt` (MCP), `approve`/`stop`/`rm` (legacy token, read + operate only). Shapes of 16 read-only commands identical to v0.5.0 on live data, and all 1505 `list --unarchived` rows identical value for value. Verified: a CLI-issued `mcp-client` session with operate is capped at approval-required (`runtime_mode_escalation_denied` on a full-access launch); the pairing-code OAuth sign-in grants the ceiling |
| v0.6.0 | 0.1.9-nightly.20261109.4443 | v0.23.0 (devbox-20261110-0049) | 2026-11-10 | `contract-check` ok: all 11 required MCP tools present (68 served, protocol `2025-06-18`), OAuth metadata, `rpc` + `dbSchemaChecked` (4 projects / 1853 threads). Probe `new` → `watch` settled `completed` → `last` = PONG → `rm`. `selftest` not run (box is full-access; the approver path was not exercised). Served 503 briefly after the restart, then 200. Pre-warm with `--version` only, as before |
| v0.7.0 | 0.1.9-nightly.20261109.4443 | v0.23.0 (devbox-20261110-0049) | 2026-11-16 | `contract-check` ok: all 11 required MCP tools present (68 served, protocol `2025-06-18`), OAuth metadata, `rpc` + `dbSchemaChecked` now including `orchestration_v2_projection_messages` (4 projects / 2223 threads). Installed through the devbox-stack pin; `hermes` restarted, the gateway's first relay poll migrated the events DB in place (four `follow_*` columns, ~55 s after the restart), no t3ctl drift. Follow-mode classification checked read-only against the 2026-11-16 incident thread: its delegated-task, PR-watch and background-command runs are followed, the web-app message that came next stops it. Suite: 25 smoke checks, 27 commands shape-compatible with v0.5.0, 97 unit tests |
| v0.7.1 | 0.1.11-nightly.20261120.4969 | v0.23.3 (Kosmi fork pin eeed6b1192) | 2026-11-22 | `contract-check` ok: all 11 required MCP tools present (59 served, server 0.1.11-nightly.20261120.4969, protocol `2025-06-18`), OAuth metadata, `rpc` + `dbSchemaChecked` (1 project / 330 threads). Run in the Kosmi container, gateway up since 2026-11-21 13:42Z; the vendored `/usr/local/bin/t3ctl` matches v0.7.1 byte for byte. `t3-events` on the v0.23.3 storage interface: a dispatched thread's completion was injected into its Discord thread and Kosmi's reply delivered there (16:47:54 → 16:48:41Z), no `AttributeError` in the gateway logs since the restart. `selftest` not run (box is full-access) |
| v0.7.1 | 0.1.16-nightly.20261208.5927 | v1.0.0 (devbox-20261208-2306) | 2026-12-08 | `contract-check` ok: all 11 required MCP tools present (63 served, server 0.1.16-nightly.20261208.5927, protocol `2025-06-18`), OAuth metadata, `rpc` + `dbSchemaChecked` (7 projects / 3806 threads). Live probe `new` → `watch` → `last` = PONG → `rm`. Hermes v1.0.0 removed `SessionDB`/`hermes_state`; t3-events only uses the gateway runner (`persistence.aio.lineage.tip`, `_classify_completion_target`, `_dispatch_plugin_message_injection(expected_session_id=)`), all still present: the relay delivered a dispatched thread's event into its Hermes conversation 12 min after the cutover, outbox has nothing pending. All callback senders already sign `X-Webhook-Signature-V2` (v1.0 rejects the body-only header with 401). `selftest` not run (box is full-access) |
| v0.8.0 | 0.1.16-nightly.20261208.5927 | v1.0.0 (devbox) | 2026-12-09 | `contract-check` ok from the release tree: all 11 required MCP tools (63 served, protocol `2025-06-18`), OAuth metadata, `rpc` + `dbSchemaChecked` now including `orchestration_v2_projection_threads` (7 projects / 3893 threads). Live, read-only: `status` on live `[cactus]` threads 0.7–2 s (background-command and monitor start times found from their launch items; a turn `completed` while T3 keeps the thread `waiting` on an awaited background command); `list --active --stale 30m --tag` 2.2 s, found the stuck threads; short id `b6a84073` resolves in 1.2 s through the SQLite index vs 15–17 s by listing; a 272-item thread now read from position 0 (T3 ≥ 0.1.11 reads newest-first without `afterPosition`). Not installed by this row: Cactus installs (root). Suite: 27 smoke checks, 27 commands shape-compatible with v0.5.0, 151 unit tests |

Behaviour changes callers may notice (not t3-version related):

- v0.9.0: `T3CTL_MAX_RUNNING=0` disables the running cap (no count gate on
  `new`; v0.8.0 rejected even the first launch at `0`). In this mode `t3ctl
  slots` reports `{"running": N, "limit": 0, "free": null, "unlimited": true,
  "parkedOnPullRequestWatch": M}` with real running and parked counts.
  Default/positive caps and their `slots` output shape are unchanged; invalid
  `T3CTL_MAX_RUNNING` values (negative, non-numeric, floats, leading zeros)
  fail closed with exit 1.
- v0.8.0 (from a month of agent usage): new `status`, `set-model`, `list
  --tag/--project/--since/--stale`, `--version`, `<command> --help`. Thread
  prefixes match `mcp:launch:` ids without that part, through T3's SQLite when
  `T3CTL_DB` is readable. Errors keep their text but now exit with distinct
  codes (3 not found, 4 ambiguous, 5 cap full, 6 moved past turn, 7
  unreachable, 8 auth, 9 busy; 1 otherwise, as before for everything);
  `--json-errors` adds a JSON line on stderr. `list` rows gain
  `backgroundTasks` and `watchingPullRequest`. `last` on a running turn with no
  reply says so (still exit 1). `new`'s running cap skips a turn waiting only
  on a PR watch, and `slots` prints the count (PR #10, merged here).
- v0.7.0 (events follow mode): after a dispatched turn ends,
  `t3-events` keeps following the thread and sends one event per turn the
  thread starts by itself (`"origin": "self"`, `startKind`, `startMessageId`,
  `startSummary`, `follow`); dispatched-turn events gain `"origin":
  "dispatch"`. A dispatched turn overtaken by such a turn is followed, not
  reported `superseded`; its own reply is still delivered. A person's
  message T3 folds into a running turn (it cancels the queued run) ends the
  follow. `t3-events managed` stays true for self-started turns.
  New `t3ctl origins` (MCP `t3_thread_read` activity view + `t3_thread_list`
  with `includeSubagents`). `T3CTL_EVENTS_FOLLOW=0` restores the old
  behaviour. The events DB gains four nullable columns, added in place.
- v0.6.1: a `say --dispatch-id` replayed after its run became visible
  reports the turn the message was first sent after as `previousTurnId`
  (recorded in the dispatch ledger at reservation), not its own run. v0.6.0
  reported the run itself, so `t3-events` watched for a turn after it and
  never delivered the reply. A ledger entry written by v0.6.0 has no
  recorded predecessor; its replay reports `none` (the message id still
  identifies the run). A replay (or re-try) of a `--dispatch-id` registers
  events only to recover a missing subscription or refresh its own: if
  another dispatch owns the thread's subscription it is left alone, and the
  receipt says `monitoring: manual`, `monitoringReason: replay-superseded`.
  t3-events decides that in one conditional SQLite upsert, so a replay
  racing a newer send cannot drop the newer one's result; a replay never
  deletes a subscription or supersedes pending events.
- v0.6.0: transport and credentials, not output. Every command keeps its
  flags and its JSON/JSONL field names and types (`tests/shapes.py` against
  v0.5.0's recorded shapes); additions only:
  - receipts gain `monitoringReason` whenever `monitoring` is `manual`;
    `token status` gains an `mcp` object; `contract-check` gains `mcp` and
    `oauth`; `new`/`say` accept `--dispatch-id` (reuse a lost receipt's
    `dispatchId`: T3 returns the same thread/message, no new work).
  - threads `new` creates are now named `mcp:launch:<hash>` by T3 (were UUIDs).
  - message `createdAt` in `show` is the timeline item's last update
    (MCP exposes no creation time); for user messages that is the same.
  - `show` on a thread imported from V1 (no runs) lists its run-less
    messages from the last 100 timeline items; v0.5.0 listed whatever the
    bounded snapshot held (fewer).
  - `search` is T3's own `t3_thread_search` (titles first, then message
    text; `matchedIn` is still `title`, `user` or `assistant`); a `--limit`
    above 50 is capped at 50.
  - `models` counts only unarchived threads (MCP lists no archived ones).
  - `show -n N` reads at most the last 50 turns (`t3_thread_read`'s
    `runLimit` maximum); `-n 0` means those 50. v0.5.0 read a bounded
    snapshot, so `-n 0` was never the full history either.
  - a `--dispatch-id` replay under a rotated MCP credential is refused (T3
    de-duplicates only within one credential); t3ctl keeps a ledger of
    dispatch id → kind, target, credential fingerprint in
    `T3CTL_DISPATCH_LEDGER` (default `$T3CTL_MCP_TOKEN_FILE.dispatches`,
    0600, 35 days), reserved under a lock before sending and marked accepted
    on the receipt. A same-credential replay of an *accepted* dispatch
    returns the original message and skips `--expect-turn`/the running cap,
    which it already passed; a reserved-but-unconfirmed one is re-checked.
    A ledger that cannot be locked, read or written refuses the dispatch.
    Each dispatch pins its credential: a 401 mid-dispatch stops with "may be
    partly sent" instead of re-minting and re-sending.
  - `say` checks the target mode against `T3CTL_MCP_ACCESS` before changing
    anything, and if T3 still refuses the message (a credential minted at a
    lower ceiling) it restores the modes/model it had changed.
  - `watch` waits server-side (`t3_thread_wait`) in slices of
    `T3CTL_WATCH_SLICE` (15 s); a pending approval or question is noticed at
    the next slice, at most 15 s late. The relay's `--timeout 0` checks are
    unaffected.
  - timing on this box (1505 threads): `list` 1.3–3.7 s, `show`/`last`/`watch
    --timeout 0`/`search` under 1.5 s (all faster than v0.5.0's ~2–5 s), but
    `list --unarchived` ~10 s and `models` ~7 s: MCP pages threads 100 at a
    time and each page re-reads the whole shell server-side.
  - credentials: two tokens (see README). The legacy token is re-minted with
    `T3CTL_TOKEN_SCOPES` (read + operate) instead of every scope, and the
    MCP token cannot act on a thread in a mode above `T3CTL_MCP_ACCESS`
    (`runtime_mode_escalation_denied`, reported with the reason). With
    `T3CTL_ALLOW_FULL_ACCESS=0` that ceiling is `auto`, so `say` to someone
    else's full-access thread is refused by T3 rather than sent.
- v0.5.0: `t3ctl list` with no flag returns only the app's inbox
  (unsettled, unarchived threads) instead of every non-archived thread.
  `--unsettled` is an alias; the old default output is `--unarchived`;
  `--active` and `--all` are unchanged.

**t3ctl ≥ v0.6.0 needs t3 ≥ 0.1.0** (MCP orchestration: thread
launch/send/wait/read/organize, pending requests, `mcp-client` sessions and
the OAuth pairing-code approval; verified on 0.1.6-nightly.20261030.3917).
**t3ctl ≤ v0.2.0 cannot drive t3 ≥ 0.0.46** (orchestration V2: HTTP
dispatch removed, protocol header required on reads) and v0.3.0 cannot drive
t3 < 0.0.46. Bump `T3_VERSION` and the t3ctl pin together. V2 seeds its own
`statev2.sqlite` from `state.sqlite` **once**, the first time it starts:
after a rollback to V1, move `statev2.sqlite*` aside before upgrading again or
everything done on V1 in between is missing from V2.

## Dependencies (v0.6.0)

MCP (`POST /mcp`, `mcp-protocol-version: 2025-06-18`, `mcp-session-id`;
`contract-check` fails naming any missing tool): `t3_project_list`,
`t3_thread_list`, `t3_thread_read`, `t3_thread_search`, `t3_thread_launch`,
`t3_thread_send`, `t3_thread_wait`, `t3_thread_configure`,
`t3_thread_organize`, `t3_thread_interrupt`, `t3_pending_request`.

MCP credential minting: `t3 auth pairing create --scope …` (the scopes of
the access level, contracts `mcpClientScopes`), then `POST
/oauth/mcp/register`, `POST /oauth/mcp/decision` (`pairing-code`),
`POST /oauth/mcp/token` (PKCE S256); `t3 auth session list --json` finds the
new session id by its unique client label; `t3 auth session revoke`.
`contract-check` reads `/.well-known/oauth-authorization-server`.

Still on the internal API (`bin/t3ctl-legacy.sh`, legacy token), each because
MCP cannot do it:

| call | used by | why not MCP |
|---|---|---|
| `GET /api/orchestration/shell` | `list --all`, `approve-callbacks`, `project add` (existing check) | `t3_thread_list` has no archived threads; the approver reads only this path |
| `GET /api/orchestration/threads/<id>/bounded` | `approvals`, `approvals` and `userInputs` in `show`/`watch`, `approve-callbacks`, `stop` | MCP cannot tie an approval to its exact command (`nativeItemRef`); MCP's questions lack `responseMode`; provider sessions |
| RPC `orchestration.dispatchCommand` `runtime-request.respond` | `approve`, `approve-callbacks` | `t3_pending_request` cannot answer approvals |
| RPC `thread.delete` | `rm`, `selftest` cleanup | no delete tool |
| RPC `run.interrupt` + `provider-session.detach` | `stop` | MCP's stop leaves provider sessions attached |
| RPC `thread.runtime-mode.set`, `thread.interaction-mode.set` | `say --mode/--full-access/--plan/--execute` | MCP keeps a thread's modes fixed |
| RPC `projects.mutate` | `project add`, `project set-model` | `t3_project_create/update` need a full-access ceiling |
| RPC `orchestration.searchThreads` | `contract-check` only | probes the `/ws` leg and auth |
| SQLite `orchestration_v2_projection_runs` | `t3-events managed`/`turn` | runs inside the coding session (t3-notify, as the t3 user), which holds no t3ctl credential |
| SQLite `orchestration_v2_projection_messages` (`createdBy`, `creationSource`, `notification`) | `t3-events managed` during a follow | same; who started each run after the dispatched one |
| SQLite `orchestration_v2_projection_threads` (`thread_id`, `title`, `archived_at`, `deleted_at`) | thread id prefixes (`t3-mcp resolve`), optional | MCP has no id-prefix lookup; without the DB t3ctl lists every thread instead |
| MCP `pendingBackgroundTasks`, `blockedOnThreadWait` on `t3_thread_read`/`t3_thread_list` (T3 ≥ 0.1.11) | `status`, `slots`, `new`'s cap | absent on older T3: no background work is reported |

Fields derived rather than read: `lastError` is the latest run's `error`
item; pending approvals vs questions are `pendingRequestCount` minus
`t3_pending_request list`; message→run ownership is the user-message item's
`runId`.

Known fragile points, in the order they have actually broken or are most
likely to:

0. MCP tool names/arguments and the OAuth pairing-code approval (new in
   v0.6.0; `contract-check` covers the tools, a failed rotation alerts and
   keeps the working token).
1. The orchestration protocol version (`2`: the `x-t3-orchestration-protocol`
   header on reads, `?orchestrationProtocol=2` on `/ws`). A bump shows up as
   400s on reads and a 426 on the WebSocket upgrade.
2. Approval correlation — `approval_request` turn item ↔ `command_execution`
   item by `nativeItemRef.nativeId`; the approver keys on the command found
   there and fails closed (left for a human) when there is none.
3. V2 command fields (`thread.create`, `message.dispatch` with
   `dispatchMode` and `createdBy`/`creationSource`, `runtime-request.respond`,
   `run.interrupt`, `provider-session.detach`) and `projects.mutate`.
4. Shell thread fields used by `list`/`watch` (`latestRunId`, `activeRunId`,
   `status`, `pendingRuntimeRequest`, `settledOverride`) and the bounded
   snapshot's `runs`/`runtimeRequests`/`turnItems`/`messages`.
5. `t3-events`' SQL on `orchestration_v2_projection_runs`
   (`json_extract(payload_json, '$.userMessageId')`).
6. Who started a run, which follow mode depends on: the MCP activity view
   shows a person's or a sender's turn start as a `user_message` item with
   `createdBy`/`creationSource`, and an agent-made one (subagent and
   delegated-task results, PR watch, background command) as a
   `notification` item whose `itemId` is `turn-item:message:` + the
   URL-encoded message id; PR-watch message ids start `message:pr-watch:`,
   answers `async-answer:`. If T3 changes this, unrecognised starts are
   followed (`startKind: unknown`), never silently dropped; `managed` then
   answers false (a duplicate legacy callback, not a missing one).

## Known limits (v0.6.0)

- Dispatch ledger: a `--dispatch-id` older than the 35-day retention is
  treated as new; a failed ledger update leaves an entry at an earlier state;
  an `attempted` dispatch whose send was in fact accepted (uncertain
  delivery) cannot be recovered with its original `--expect-turn` — the
  stale-turn guard refuses, so read the thread (`t3ctl last`) instead.
- `watch` notices a pending approval/question at the next
  `T3CTL_WATCH_SLICE` boundary (≤ 15 s): `t3_thread_wait` ends only on a
  terminal run.
- `list --unarchived` (~10–15 s) and `models` (~7 s) on a 1500-thread box:
  MCP pages 100 threads at a time and every page re-reads the shell.
- The MCP credential's TTL is T3's fixed 30 d for OAuth sign-ins
  (`T3CTL_TOKEN_TTL` applies to the legacy token only). Its session id is found
  by its unique client label in `auth session list`; if that fails, the
  rotation warns and that session expires by TTL instead of being revoked.
- At a full-access ceiling T3 adds `settings:write` and
  `source-control:write` to the MCP credential (server policy; usable on
  `/mcp` only).
- The pairing-code approval (`/oauth/mcp/decision`) is an app API used
  headless: if T3 changes it, rotation fails loudly (alert) and the working
  token stays until it expires.
