"""v0.8.0: what a month of agent usage asked for (Cactus transcripts, 27 Oct – 9 Dec 2026).

Each test names the problem it pins: short `mcp:launch:` ids, a compact
`status`, stall listing, list filters, background work after a turn
ends, `set-model`, typed exit codes, `--help`/`--version`, `last` on a
running turn. All against tests/fake_t3_server.py, no live T3.
"""
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import time
import unittest
from datetime import datetime, timedelta, timezone

from test_transport import CLI, TransportCase
from fake_t3_server import normalise

LAUNCH = 'mcp:launch:'
DEEP = LAUNCH + 'b6a840737855e122eba5d968f7125fc8fab9b4fce8b9c45f55f9f2cc20439e28'
TWIN = LAUNCH + 'b6a8ffff7855e122eba5d968f7125fc8fab9b4fce8b9c45f55f9f2cc20439e28'


def stamp(minutes_ago):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat(timespec='milliseconds').replace('+00:00', 'Z')


class UsageCase(TransportCase):
    """The fake T3 plus a [test] thread whose turn ended but still awaits a background command."""

    def setUp(self):
        super().setUp()
        self.env['T3CTL_TAG'] = '[test]'
        # A [test] thread launched over MCP whose turn ended 40 min ago but still
        # awaits a background command (T3 keeps it `waiting`), as on the box today.
        self.deep = self.add_thread({
            'id': DEEP, 'title': '[test] deep-mosasaur', 'updatedAt': stamp(40),
            'runs': [{'id': 'run-deep', 'status': 'completed', 'userMessageId': 'deep-msg',
                      'startedAt': stamp(50), 'completedAt': stamp(40)}],
            'messages': [{'id': 'deep-msg', 'role': 'user', 'text': 'go', 'runId': 'run-deep', 'createdAt': stamp(50)},
                         {'role': 'assistant', 'text': 'Started the suite in the background.', 'runId': 'run-deep',
                          'createdAt': stamp(41)}],
            'activity': [{'type': 'command_execution', 'runId': 'run-deep', 'updatedAt': stamp(45),
                          'text': '$ bun test\nCommand running in background with ID: bg42x. Output is being written to: /tmp/x'}],
            'pendingBackgroundTasks': [{'taskId': 'bg42x', 'kind': 'command', 'description': 'Run the full suite',
                                        'awaited': True}]})

    def add_thread(self, t):
        t = normalise({'projectId': 'project', 'runtimeMode': 'approval-required', 'interactionMode': 'default',
                       'modelSelection': {'instanceId': 'claudeAgent', 'model': 'claude-opus-5-5'}, **t})
        self.server.state.threads[t['id']] = t
        return t

    def run_cli(self, *args, env=None):
        return subprocess.run(['bash', CLI, *args], text=True, capture_output=True,
                              env={**self.env, **(env or {})}, timeout=60)

    def lines(self, out):
        return [json.loads(line) for line in out.splitlines() if line.strip()]

    def mcp_calls(self):
        return list(getattr(self.server.state, 'calls', []))


class UsageTest(UsageCase):
    # ---- 1. short ids ---------------------------------------------------------------
    def test_short_id_finds_an_mcp_launch_thread(self):
        out = self.run_cli('last', 'b6a84073', '--json')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)['threadId'], DEEP)
        self.assertEqual(json.loads(self.run_cli('last', LAUNCH + 'b6a84073', '--json').stdout)['threadId'], DEEP)

    def test_ambiguous_prefix_still_errors_and_names_the_candidates(self):
        self.add_thread({'id': TWIN, 'title': '[test] twin', 'runs': []})
        out = self.run_cli('show', 'b6a8')
        self.assertEqual(out.returncode, 4)
        self.assertIn("'b6a8' matches 2 threads", out.stderr)
        self.assertIn(DEEP, out.stderr)
        self.assertIn(TWIN, out.stderr)
        self.assertEqual(self.run_cli('last', 'b6a84', '--json').returncode, 0)   # longer prefix: unique

    def test_unknown_id_is_not_found_exit_3(self):
        out = self.run_cli('show', 'feedbeef')
        self.assertEqual(out.returncode, 3)
        self.assertEqual(out.stderr.strip(), "t3ctl: no thread matches 'feedbeef' (t3ctl list)")

    def test_resolution_reads_t3s_sqlite_index_instead_of_listing(self):
        db = self.path / 'state-threads.sqlite'
        with sqlite3.connect(db) as c:
            c.execute('CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT PRIMARY KEY, title TEXT, '
                      'archived_at TEXT, deleted_at TEXT, updated_at TEXT)')
            now = self.thread['updatedAt']   # the server's newest thread, as current as the server says
            c.executemany('INSERT INTO orchestration_v2_projection_threads VALUES (?,?,?,?,?)',
                          [(DEEP, '[test] deep-mosasaur', None, None, now), ('test-thread', '[test] task', None, None, now),
                           (TWIN, 'deleted twin', None, '2026-12-01', now),
                           (LAUNCH + 'b6a8eeee', 'archived', '2026-12-01', None, now)])
        before = len(self.server.state.dispatched)
        calls = self.mcp_calls()
        out = self.run_cli('last', 'b6a8', '--json', env={'T3CTL_DB': str(db)})
        self.assertEqual(out.returncode, 0, out.stderr)   # deleted and archived rows are not candidates
        self.assertEqual(json.loads(out.stdout)['threadId'], DEEP)
        listed = [args for name, args in self.mcp_calls()[len(calls):] if name == 't3_thread_list']
        self.assertEqual(listed, [{'allProjects': True, 'limit': 1}], 'only the DB-identity probe, no listing')
        self.assertEqual(len(self.server.state.dispatched), before)

    # ---- 2. status ------------------------------------------------------------------
    def test_status_is_one_line_per_thread_with_what_it_waits_on(self):
        out = self.run_cli('status', 'b6a84073', 'test-thread', 'nope1234')
        self.assertEqual(out.returncode, 3, 'exit code of the first failed thread')
        deep, plain, bad = self.lines(out.stdout)
        self.assertEqual((deep['threadId'], deep['status'], deep['runStatus']), (DEEP, 'waiting', 'completed'))
        self.assertEqual(deep['title'], '[test] deep-mosasaur')
        [bg] = deep['background']
        self.assertEqual((bg['taskId'], bg['kind'], bg['awaited'], bg['description']),
                         ('bg42x', 'background-command', True, 'Run the full suite'))
        self.assertAlmostEqual(bg['runningSeconds'], 45 * 60, delta=120)
        self.assertTrue(deep['waiting'].startswith('Waiting · background-command · Run the full suite · 4'), deep['waiting'])
        self.assertAlmostEqual(deep['turnAgeSeconds'], 50 * 60, delta=120)
        self.assertAlmostEqual(deep['idleSeconds'], 41 * 60, delta=120)
        self.assertTrue(deep['stalled'], 'no activity for 41 min ≥ the 30 min default')
        self.assertEqual(deep['staleAfterSeconds'], 1800)
        for key in ('turn', 'turnId', 'session', 'lastActivityAt', 'pendingApprovals', 'pendingUserInput', 'lastError', 'current'):
            self.assertIn(key, deep)
        self.assertEqual(plain['threadId'], 'test-thread')
        self.assertFalse(plain['stalled'])          # idle thread: not active, so never stalled
        self.assertEqual(bad, {'query': 'nope1234', 'threadId': None,
                               'error': {'code': 'not_found', 'message': "no thread matches 'nope1234'", 'exit': 3}})
        self.assertIn('nope1234', out.stderr)

    def test_status_stale_threshold_and_foreground_item(self):
        self.assertFalse(self.lines(self.run_cli('status', 'b6a84073', '--stale', '2h').stdout)[0]['stalled'])
        self.deep['activity'].append({'type': 'command_execution', 'status': 'running', 'runId': 'run-deep',
                                      'updatedAt': stamp(3), 'text': '$ bun run build'})
        line = self.lines(self.run_cli('status', 'b6a84073').stdout)[0]
        self.assertEqual(line['current']['type'], 'command_execution')
        self.assertTrue(line['waiting'].startswith('Running · command · bun run build · '), line['waiting'])
        self.assertFalse(line['stalled'])

    def test_status_never_prints_nothing(self):
        out = self.run_cli('status', 'nope1234')
        self.assertEqual(out.returncode, 3)
        self.assertEqual(self.lines(out.stdout)[0]['error']['code'], 'not_found')   # parseable even on failure

    # ---- 3/4. stall listing, list filters ------------------------------------------------
    def test_list_stale_lists_stuck_active_threads_only(self):
        self.add_thread({'id': 'busy', 'title': '[test] busy', 'updatedAt': stamp(1),
                         'runs': [{'id': 'r-busy', 'status': 'running', 'userMessageId': 'mb', 'startedAt': stamp(2)}],
                         'messages': [{'id': 'mb', 'role': 'user', 'text': 'x', 'runId': 'r-busy', 'createdAt': stamp(1)}]})
        out = self.run_cli('list', '--active', '--stale', '30m')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual([l['threadId'] for l in self.lines(out.stdout)], [DEEP])
        self.assertEqual([l['threadId'] for l in self.lines(self.run_cli('list', '--stale', '30m', '--tag').stdout)], [DEEP])
        self.assertEqual(self.lines(self.run_cli('list', '--stale', '2h').stdout), [])

    def test_list_tag_since_and_project_filters(self):
        self.add_thread({'id': 'old-ours', 'title': '[test] old', 'updatedAt': stamp(60 * 24 * 5),
                         'runs': [{'id': 'r-old', 'status': 'completed', 'userMessageId': 'mo'}]})
        self.add_thread({'id': 'mine', 'title': 'not tagged', 'updatedAt': stamp(5),
                         'runs': [{'id': 'r-m', 'status': 'completed', 'userMessageId': 'mm'}]})
        self.server.state.projects = [{'id': 'project', 'title': 'repo', 'workspaceRoot': '/r', 'defaultModelSelection': None}]
        ids = lambda *a: {r['id'] for r in self.lines(self.run_cli('list', '--unarchived', *a).stdout)}
        self.assertEqual(ids('--tag', '--since', '2d'), {DEEP, 'test-thread'})   # test-thread: [test], updated now
        self.assertEqual(ids('--since', '2d'), {DEEP, 'test-thread', 'mine'})
        self.assertEqual(ids('--tag'), {DEEP, 'test-thread', 'old-ours'})
        self.assertEqual(ids('--project', 'project', '--tag', '--since', '30m'), {'test-thread'})
        self.assertEqual(self.run_cli('list', '--project', 'elsewhere').returncode, 3)   # unknown project
        bad = self.run_cli('list', '--since', 'yesterday')
        self.assertNotEqual(bad.returncode, 0)

    def test_list_rows_keep_their_fields_and_show_background_work(self):
        rows = {r['id']: r for r in self.lines(self.run_cli('list', '--unarchived').stdout)}
        row = rows[DEEP]
        for key in ('id', 'title', 'project', 'mode', 'session', 'turn', 'settled', 'snoozedUntil',
                    'pendingApprovals', 'pendingUserInput', 'lastError', 'updatedAt'):
            self.assertIn(key, row)
        self.assertEqual((row['backgroundTasks'], row['watchingPullRequest']), (1, False))

    # ---- 5/6. background work on say --model, set-model --------------------------------------
    def test_say_model_on_a_busy_thread_says_what_is_still_running(self):
        self.add_thread({'id': 'other-model', 'title': '[test] codex user', 'runs': [],
                         'modelSelection': {'instanceId': 'codex', 'model': 'gpt-6.2-sol'}})
        out = self.run_cli('say', 'b6a84073', 'next step', '--model', 'gpt-6.2-sol')
        self.assertEqual(out.returncode, 9, out.stderr)
        self.assertIn('still running background work', out.stderr)
        self.assertIn('Run the full suite (background-command, 4', out.stderr)
        self.assertEqual([c for c in self.server.state.dispatched if c['type'] == 'mcp.t3_thread_send'], [])

    def test_set_model_prints_and_sets_the_selection_with_options(self):
        out = self.run_cli('set-model', 'test-thread')
        self.assertEqual(json.loads(out.stdout), {'instanceId': 'codex', 'model': 'test'})
        out = self.run_cli('set-model', 'test-thread', 'claudeAgent', 'claude-opus-5-5', 'effort=high', 'fastMode=false')
        self.assertEqual(out.returncode, 0, out.stderr)
        expect = {'instanceId': 'claudeAgent', 'model': 'claude-opus-5-5',
                  'options': [{'id': 'effort', 'value': 'high'}, {'id': 'fastMode', 'value': False}]}
        self.assertEqual(json.loads(out.stdout), expect)
        self.assertEqual(self.thread['modelSelection'], expect)
        self.assertNotEqual(self.run_cli('set-model', 'test-thread', 'claudeAgent').returncode, 0)   # needs instance AND model
        self.assertEqual(self.run_cli('set-model', 'b6a84073', 'codex', 'gpt-6.2-sol').returncode, 9)

    # ---- 7. exit codes ----------------------------------------------------------------------
    def test_cap_refusal_keeps_its_sentence_and_exits_5(self):
        self.env['T3CTL_MAX_RUNNING'] = '2'   # deep-mosasaur (awaiting a background command) + this live turn
        self.thread['title'] = '[test] task'
        self.thread['runs'].append({'id': 'live', 'status': 'running', 'userMessageId': 'lm'})
        self.server.state.projects = [{'id': 'project', 'title': 'repo', 'workspaceRoot': '/r', 'defaultModelSelection': None}]
        out = self.run_cli('new', 'project', 'do things')
        self.assertEqual(out.returncode, 5, out.stderr)
        self.assertEqual(out.stderr.strip(), 't3ctl: 2 [test] turns already running (limit 2) — finish or interrupt one '
                                             'first, or raise T3CTL_MAX_RUNNING')
        js = self.run_cli('--json-errors', 'new', 'project', 'do things')
        err = json.loads(js.stderr.strip().splitlines()[-1])['error']
        self.assertEqual((err['code'], err['exit']), ('cap_full', 5))
        self.assertIn('2 [test] turns already running (limit 2)', err['message'])

    def test_moved_past_turn_exits_6(self):
        out = self.run_cli('say', 'test-thread', 'x', '--expect-turn', 'some-older-turn')
        self.assertEqual(out.returncode, 6)
        self.assertIn('has moved past turn some-older-turn', out.stderr)

    def test_unreachable_and_auth_exit_7_and_8(self):
        out = self.run_cli('last', 'test-thread', env={'T3CTL_URL': 'http://127.0.0.1:9'})
        self.assertEqual(out.returncode, 7, out.stderr)
        js = self.run_cli('last', 'test-thread', env={'T3CTL_URL': 'http://127.0.0.1:9', 'T3CTL_JSON_ERRORS': '1'})
        self.assertEqual(json.loads(js.stderr.strip().splitlines()[-1])['error']['code'], 'unreachable')
        self.env['T3CTL_TOKEN_MODE'] = 'file'
        self.env['T3CTL_MCP_TOKEN_FILE'] = str(self.path / 'missing.mcp')
        self.assertEqual(self.run_cli('last', 'test-thread').returncode, 8)

    # ---- 8. --help, --version, last on a running turn --------------------------------------
    def test_every_command_prints_its_usage_on_help(self):
        for cmd in ('list', 'status', 'set-model', 'say', 'new', 'show', 'last', 'watch', 'answer', 'slots',
                    'interrupt', 'settle', 'approve', 'project', 'token'):
            out = self.run_cli(cmd, '--help')
            self.assertEqual(out.returncode, 0, (cmd, out.stderr))
            self.assertIn(f't3ctl {cmd}', out.stdout, cmd)
            self.assertNotIn('unknown flag', out.stderr)
        self.assertEqual(self.run_cli('--version').stdout.strip(), 't3ctl 0.9.0')

    def test_last_on_a_running_turn_says_it_is_running(self):
        self.add_thread({'id': 'fresh', 'title': '[test] fresh',
                         'runs': [{'id': 'r-fresh', 'status': 'running', 'userMessageId': 'mf'}],
                         'messages': [{'id': 'mf', 'role': 'user', 'text': 'start', 'runId': 'r-fresh'}]})
        out = self.run_cli('last', 'fresh')
        self.assertEqual(out.returncode, 1)
        self.assertIn("current turn r-fresh is still running and has no assistant reply yet", out.stderr)
        self.add_thread({'id': 'quiet', 'title': '[test] quiet',
                         'runs': [{'id': 'r-q', 'status': 'completed', 'userMessageId': 'mq'}],
                         'messages': [{'id': 'mq', 'role': 'user', 'text': 'start', 'runId': 'r-q'}]})
        self.assertIn('has no assistant reply in its recent turns', self.run_cli('last', 'quiet').stderr)


class ReviewFindingsTest(UsageCase):
    """Regressions for the cross-family review of PR #11 (gpt-6.2-sol)."""

    def thread_db(self, rows):
        db = self.path / 'other.sqlite'
        with sqlite3.connect(db) as c:
            c.execute('CREATE TABLE IF NOT EXISTS orchestration_v2_projection_threads (thread_id TEXT PRIMARY KEY, title TEXT, '
                      'archived_at TEXT, deleted_at TEXT, updated_at TEXT)')
            c.executemany('INSERT OR REPLACE INTO orchestration_v2_projection_threads VALUES (?,?,NULL,NULL,?)',
                          [r if len(r) == 3 else (*r, self.thread['updatedAt']) for r in rows])
        return str(db)

    def test_another_servers_db_cannot_pick_a_thread(self):
        # The DB knows one b6a8 thread, this server has two: the DB is not this server's
        # (it lacks the server's newest thread), so the listing decides → ambiguous.
        self.add_thread({'id': TWIN, 'title': '[test] twin', 'runs': [], 'updatedAt': stamp(0)})
        db = self.thread_db([(DEEP, 'deep')])
        out = self.run_cli('say', 'b6a8', 'go', env={'T3CTL_DB': db})
        self.assertEqual(out.returncode, 4, out.stderr)
        self.assertEqual([c for c in self.server.state.dispatched if c['type'] == 'mcp.t3_thread_send'], [])

    def test_a_db_match_gone_from_the_server_falls_back_to_the_listing(self):
        newest = max(self.server.state.threads.values(), key=lambda t: t['updatedAt'])['id']
        db = self.thread_db([(newest, 'newest'), (LAUNCH + 'b6a80000', 'deleted on the server since')])
        out = self.run_cli('last', 'b6a8', '--json', env={'T3CTL_DB': db})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)['threadId'], DEEP)

    def test_help_as_a_flag_value_is_kept(self):
        self.server.state.projects = [{'id': 'project', 'title': 'repo', 'workspaceRoot': '/r',
                                       'defaultModelSelection': {'instanceId': 'codex', 'model': 'test'}}]
        out = self.run_cli('new', 'project', 'do it', '--title', '--help')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)['title'], '[test] --help')
        self.assertIn('t3ctl show <thread>', self.run_cli('show', 'test-thread', '--help').stdout)

    def test_list_all_project_keeps_to_that_project(self):
        self.server.state.projects = [{'id': 'project', 'title': 'repo', 'workspaceRoot': '/r', 'defaultModelSelection': None},
                                      {'id': 'p2', 'title': 'other', 'workspaceRoot': '/o', 'defaultModelSelection': None}]
        self.add_thread({'id': 'elsewhere', 'title': '[test] elsewhere', 'projectId': 'p2', 'archivedAt': stamp(1),
                         'runs': []})
        ids = {r['id'] for r in self.lines(self.run_cli('list', '--all', '--project', 'repo').stdout)}
        self.assertNotIn('elsewhere', ids)
        self.assertIn(DEEP, ids)
        self.assertIn('elsewhere', {r['id'] for r in self.lines(self.run_cli('list', '--all', '--project', 'other').stdout)})

    def test_slots_and_new_keep_unreachable_exit_7(self):
        self.assertEqual(self.run_cli('slots', env={'T3CTL_URL': 'http://127.0.0.1:9'}).returncode, 7)

    def test_status_without_a_credential_still_prints_a_line_per_thread(self):
        out = self.run_cli('status', 'a1', 'b2', env={'T3CTL_TOKEN_MODE': 'file', 'T3CTL_MCP_TOKEN_FILE': str(self.path / 'nope')})
        self.assertEqual(out.returncode, 8)
        self.assertEqual([(l['query'], l['error']['code']) for l in self.lines(out.stdout)], [('a1', 'auth'), ('b2', 'auth')])
        js = self.run_cli('--json-errors', 'status', 'nope1234')
        self.assertEqual(js.returncode, 3)
        self.assertEqual(json.loads(js.stderr.strip().splitlines()[-1])['error']['code'], 'not_found')

    def test_last_after_an_earlier_reply_marks_the_running_turn(self):
        self.add_thread({'id': 'cont', 'title': '[test] cont',
                         'runs': [{'id': 'r1', 'status': 'completed', 'userMessageId': 'm1'},
                                  {'id': 'r2', 'status': 'running', 'userMessageId': 'm2'}],
                         'messages': [{'id': 'm1', 'role': 'user', 'text': 'a', 'runId': 'r1'},
                                      {'role': 'assistant', 'text': 'first reply', 'runId': 'r1'},
                                      {'id': 'm2', 'role': 'user', 'text': 'b', 'runId': 'r2'}]})
        js = json.loads(self.run_cli('last', 'cont', '--json').stdout)
        self.assertEqual((js['turnId'], js['turn'], js['textTurnId'], js['text']), ('r2', 'running', 'r1', 'first reply'))
        plain = self.run_cli('last', 'cont')
        self.assertEqual((plain.returncode, plain.stdout), (0, 'first reply\n'))
        self.assertIn("turn r2 is still running with no reply yet; this is the previous turn's reply", plain.stderr)

    def test_background_start_is_the_launch_not_a_later_mention(self):
        self.deep['activity'].append({'type': 'dynamic_tool', 'runId': 'run-deep', 'updatedAt': stamp(20),
                                      'text': '{"task_id":"bg42x","block":false} → still running (output of bg42x so far)'})
        [bg] = self.lines(self.run_cli('status', 'b6a84073').stdout)[0]['background']
        self.assertAlmostEqual(bg['runningSeconds'], 45 * 60, delta=120)

    def test_a_queued_turn_has_no_start_or_age(self):
        self.add_thread({'id': 'queued', 'title': '[test] queued',
                         'runs': [{'id': 'rq', 'status': 'queued', 'userMessageId': 'mq', 'neverStarted': True,
                                   'requestedAt': stamp(2)}]})
        line = self.lines(self.run_cli('status', 'queued').stdout)[0]
        self.assertEqual((line['turnStartedAt'], line['turnAgeSeconds']), (None, None))
        self.assertIsNotNone(line['turnRequestedAt'])

    def test_list_stale_with_nothing_stale_prints_nothing(self):
        out = self.run_cli('list', '--stale', '1d')
        self.assertEqual((out.returncode, out.stdout), (0, ''))


class ReviewRound2Test(UsageCase):
    """Regressions for review round 2 (gpt-6.2-sol)."""

    def thread_db(self, rows):
        db = self.path / 'copy.sqlite'
        with sqlite3.connect(db) as c:
            c.execute('CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT PRIMARY KEY, title TEXT, '
                      'archived_at TEXT, deleted_at TEXT, updated_at TEXT)')
            c.executemany('INSERT INTO orchestration_v2_projection_threads VALUES (?,?,NULL,NULL,?)', rows)
        return str(db)

    def test_a_stale_copy_with_the_newest_thread_cannot_pick_one_of_two(self):
        # The copy predates the twin: it holds the newest thread, but as it was before.
        self.add_thread({'id': TWIN, 'title': '[test] twin', 'runs': []})
        newest = max(self.server.state.threads.values(), key=lambda t: t['updatedAt'])
        db = self.thread_db([(newest['id'], 'newest', stamp(60)), (DEEP, 'deep', stamp(60))])
        self.assertEqual(self.run_cli('say', 'b6a8', 'go', env={'T3CTL_DB': db}).returncode, 4)
        self.assertEqual([c for c in self.server.state.dispatched if c['type'] == 'mcp.t3_thread_send'], [])

    def test_list_stale_keeps_failure_exit_codes(self):
        self.assertEqual(self.run_cli('list', '--stale', '30m', env={'T3CTL_URL': 'http://127.0.0.1:9'}).returncode, 7)
        self.assertNotEqual(self.run_cli('list', '--stale', 'soon').returncode, 0)

    def test_status_reports_the_latest_run_not_a_held_newer_one(self):
        self.add_thread({'id': 'held', 'title': '[test] held',
                         'runs': [{'id': 'r1', 'status': 'completed', 'userMessageId': 'm1', 'startedAt': stamp(10)},
                                  {'id': 'r2', 'status': 'queued', 'userMessageId': 'm2', 'held': True, 'neverStarted': True}]})
        line = self.lines(self.run_cli('status', 'held').stdout)[0]
        self.assertEqual((line['turnId'], line['runStatus']), ('r1', 'completed'))
        self.assertAlmostEqual(line['turnAgeSeconds'], 600, delta=120)

    def test_pr_watch_age_comes_from_watch_started_at(self):
        self.add_thread({'id': 'prw', 'title': '[test] parked', 'runs': [{'id': 'rp', 'status': 'completed', 'userMessageId': 'mp'}],
                         'pullRequests': [{'host': 'github.com', 'repository': 'o/r', 'number': 7, 'state': 'open',
                                           'watching': True, 'watchStartedAt': stamp(30)}],
                         'pendingBackgroundTasks': [{'taskId': 'pull-request-watch:github.com/o/r#7', 'kind': 'monitor',
                                                     'awaited': True, 'description': 'Watching pull request #7'}]})
        [bg] = self.lines(self.run_cli('status', 'prw').stdout)[0]['background']
        self.assertEqual(bg['kind'], 'pull-request-watch')
        self.assertAlmostEqual(bg['runningSeconds'], 1800, delta=120)

    def test_monitor_launch_in_t3s_tool_json(self):
        self.deep['pendingBackgroundTasks'].append({'taskId': 'mon7', 'kind': 'monitor', 'awaited': True, 'description': 'tail logs'})
        self.deep['activity'].append({'type': 'dynamic_tool', 'runId': 'run-deep', 'updatedAt': stamp(25), 'text': json.dumps(
            {'toolName': 'Monitor', 'input': {'command': 'tail -F x', 'description': 'tail logs'},
             'output': {'taskId': 'mon7', 'timeoutMs': 1800000, 'persistent': False}}, indent=2)})
        self.deep['activity'].append({'type': 'dynamic_tool', 'runId': 'run-deep', 'updatedAt': stamp(5),
                                      'text': json.dumps({'toolName': 'TaskOutput', 'input': {'task_id': 'mon7'}}, indent=2)})
        bg = {b['taskId']: b for b in self.lines(self.run_cli('status', 'b6a84073').stdout)[0]['background']}
        self.assertAlmostEqual(bg['mon7']['runningSeconds'], 25 * 60, delta=120)

    def test_an_empty_credential_file_is_an_auth_failure_with_rows(self):
        empty = self.path / 'empty.mcp'
        empty.write_text('  \n')
        out = self.run_cli('status', 'a1', env={'T3CTL_TOKEN_MODE': 'file', 'T3CTL_MCP_TOKEN_FILE': str(empty)})
        self.assertEqual(out.returncode, 8)
        self.assertEqual(self.lines(out.stdout)[0]['error']['code'], 'auth')
        self.assertEqual(self.run_cli('last', 'test-thread', env={'T3CTL_TOKEN_MODE': 'file',
                                                                  'T3CTL_MCP_TOKEN_FILE': str(empty)}).returncode, 8)

    def test_list_all_project_by_id_with_a_shared_title(self):
        self.server.state.projects = [{'id': 'project', 'title': 'repo', 'workspaceRoot': '/r', 'defaultModelSelection': None},
                                      {'id': 'p2', 'title': 'repo', 'workspaceRoot': '/r2', 'defaultModelSelection': None}]
        self.add_thread({'id': 'twin-project', 'title': '[test] other repo', 'projectId': 'p2', 'runs': []})
        ids = {r['id'] for r in self.lines(self.run_cli('list', '--all', '--project', 'project').stdout)}
        self.assertNotIn('twin-project', ids)
        self.assertIn(DEEP, ids)
        rows = self.lines(self.run_cli('list', '--all').stdout)
        self.assertTrue(all('projectId' in r for r in rows))

    def test_help_after_a_switch(self):
        out = self.run_cli('new', 'project', 'x', '--plan', '--help')
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn('t3ctl new <project>', out.stdout)

    def test_last_notes_a_runless_earlier_reply(self):
        self.add_thread({'id': 'imported', 'title': '[test] imported',
                         'runs': [{'id': 'r9', 'status': 'running', 'userMessageId': 'm9'}],
                         'messages': [{'role': 'assistant', 'text': 'imported reply'},
                                      {'id': 'm9', 'role': 'user', 'text': 'new', 'runId': 'r9'}]})
        out = self.run_cli('last', 'imported')
        self.assertEqual(out.stdout, 'imported reply\n')
        self.assertIn('turn r9 is still running with no reply yet', out.stderr)


class ReviewRound3Test(UsageCase):
    """Regressions for review round 3 (gpt-6.2-sol)."""

    def test_an_archived_single_db_match_is_not_taken(self):
        self.thread['updatedAt'] = stamp(0)
        self.add_thread({'id': TWIN, 'title': '[test] archived twin', 'archivedAt': stamp(1), 'runs': []})
        db = self.path / 'live.sqlite'
        with sqlite3.connect(db) as c:
            c.execute('CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT PRIMARY KEY, title TEXT, '
                      'archived_at TEXT, deleted_at TEXT, updated_at TEXT)')
            c.executemany('INSERT INTO orchestration_v2_projection_threads VALUES (?,?,NULL,NULL,?)',
                          [('test-thread', 'newest', self.thread['updatedAt']), (TWIN, 'archived since the copy', stamp(30))])
        out = self.run_cli('last', 'b6a8ff', '--json', env={'T3CTL_DB': str(db)})
        self.assertEqual(out.returncode, 3, out.stderr)   # the listing (unarchived) decides: no match

    def test_status_finds_the_latest_run_behind_many_held_runs(self):
        runs = [{'id': 'r0', 'status': 'completed', 'userMessageId': 'm0', 'startedAt': stamp(10)}]
        runs += [{'id': f'h{i}', 'status': 'queued', 'userMessageId': f'mh{i}', 'held': True, 'neverStarted': True}
                 for i in range(12)]
        self.add_thread({'id': 'many', 'title': '[test] many held', 'runs': runs})
        line = self.lines(self.run_cli('status', 'many').stdout)[0]
        self.assertEqual((line['turnId'], line['runStatus']), ('r0', 'completed'))
        self.assertIsNotNone(line['turnStartedAt'])

    def test_each_pr_watch_gets_its_own_age(self):
        self.add_thread({'id': 'two', 'title': '[test] two watches', 'runs': [{'id': 'r', 'status': 'completed', 'userMessageId': 'm'}],
                         'pullRequests': [{'host': 'github.com', 'repository': 'o/r', 'number': 7, 'watching': True,
                                           'watchStartedAt': stamp(30)},
                                          {'host': 'github.com', 'repository': 'o/r', 'number': 8, 'watching': True,
                                           'watchStartedAt': stamp(10)}],
                         'pendingBackgroundTasks': [{'taskId': 'pull-request-watch:github.com/o/r#7', 'kind': 'monitor', 'awaited': True},
                                                    {'taskId': 'pull-request-watch:github.com/o/r#8', 'kind': 'monitor', 'awaited': True}]})
        ages = {b['taskId'][-1]: b['runningSeconds'] for b in self.lines(self.run_cli('status', 'two').stdout)[0]['background']}
        self.assertAlmostEqual(ages['7'], 1800, delta=120)
        self.assertAlmostEqual(ages['8'], 600, delta=120)

    def test_a_crlf_only_credential_is_an_auth_failure(self):
        cred = self.path / 'crlf.mcp'
        cred.write_bytes(b' \r\n')
        out = self.run_cli('status', 'a1', env={'T3CTL_TOKEN_MODE': 'file', 'T3CTL_MCP_TOKEN_FILE': str(cred)})
        self.assertEqual(out.returncode, 8)
        self.assertEqual(self.lines(out.stdout)[0]['error']['code'], 'auth')

    def test_an_inherited_pid_is_not_a_project_filter(self):
        self.server.state.projects = [{'id': 'project', 'title': 'repo', 'workspaceRoot': '/r', 'defaultModelSelection': None}]
        ids = {r['id'] for r in self.lines(self.run_cli('list', '--all', env={'PID': 'anything'}).stdout)}
        self.assertIn(DEEP, ids)


class ReviewRound4Test(UsageCase):
    """Regressions for review round 4 (gpt-6.2-sol)."""

    def test_an_archived_match_among_several_db_matches_is_dropped(self):
        self.add_thread({'id': TWIN, 'title': '[test] archived twin', 'archivedAt': stamp(1), 'runs': []})
        db = self.path / 'lagging.sqlite'
        with sqlite3.connect(db) as c:
            c.execute('CREATE TABLE orchestration_v2_projection_threads (thread_id TEXT PRIMARY KEY, title TEXT, '
                      'archived_at TEXT, deleted_at TEXT, updated_at TEXT)')
            c.executemany('INSERT INTO orchestration_v2_projection_threads VALUES (?,?,NULL,NULL,?)',
                          [('test-thread', 'newest', self.thread['updatedAt']), (DEEP, 'deep', stamp(40)),
                           (TWIN, 'archived on the server, not in this copy', stamp(30))])
        out = self.run_cli('last', 'b6a8', '--json', env={'T3CTL_DB': str(db)})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout)['threadId'], DEEP)

    def test_a_monitor_launch_past_the_item_cap_is_read_whole(self):
        script = 'x' * 60000
        self.deep['pendingBackgroundTasks'].append({'taskId': 'monbig', 'kind': 'monitor', 'awaited': True})
        self.deep['activity'].append({'type': 'dynamic_tool', 'runId': 'run-deep', 'updatedAt': stamp(15), 'text': json.dumps(
            {'toolName': 'Monitor', 'input': {'command': script}, 'output': {'taskId': 'monbig'}}, indent=2)})
        bg = {b['taskId']: b for b in self.lines(self.run_cli('status', 'b6a84073').stdout)[0]['background']}
        self.assertAlmostEqual(bg['monbig']['runningSeconds'], 15 * 60, delta=120)

    def test_an_unreadable_legacy_credential_is_exit_8(self):
        cred = self.path / 'legacy.token'
        cred.write_text('secret\n')
        cred.chmod(0)
        if os.access(cred, os.R_OK):
            self.skipTest('running as root: every file is readable')
        out = self.run_cli('--json-errors', 'list', '--all', env={'T3CTL_TOKEN_MODE': 'file', 'T3CTL_TOKEN_FILE': str(cred)})
        self.assertEqual(out.returncode, 8, out.stderr)
        self.assertEqual(json.loads(out.stderr.strip().splitlines()[-1])['error']['code'], 'auth')


class McpReadsTest(unittest.TestCase):
    """t3-mcp against a stub with T3 0.1.16's read semantics (no afterPosition = NEWEST items)."""

    @classmethod
    def setUpClass(cls):
        from importlib.machinery import SourceFileLoader
        from importlib.util import module_from_spec, spec_from_loader
        loader = SourceFileLoader('t3mcp_under_test', str(Path(CLI).parent / 't3-mcp'))
        cls.m = module_from_spec(spec_from_loader(loader.name, loader))
        loader.exec_module(cls.m)

    def stub(self, items, newest_first=True, fail_first=None):
        """T3 >= 0.1.11 (newest_first): no afterPosition = newest page with earlierPosition, -1 = start.
        T3 <= 0.1.9: no afterPosition = from the start, -1 refused."""
        m = self.m

        class Stub:
            def __init__(self):
                self.args, self.fail = [], fail_first

            def call(self, tool, args):
                self.args.append(dict(args))
                if self.fail:
                    err, self.fail = self.fail, None
                    raise err
                after = args.get('afterPosition')
                if after == -1 and not newest_first:
                    raise m.ToolFailure('invalid_request', 'afterPosition must be >= 0')
                if after is None and newest_first:
                    page = items[-args['limit']:]
                    return {'items': page, 'hasMore': False, 'nextPosition': page[-1]['position'],
                            'earlierPosition': page[0]['position'] if page[0]['position'] > 0 else None}
                after = -1 if after is None else after
                rest = [i for i in items if i['position'] > after]
                page = rest[:args['limit']]
                return {'items': page, 'hasMore': len(rest) > len(page),
                        'nextPosition': page[-1]['position'] if page else None}
        return Stub()

    def items(self, n):
        return [{'position': i, 'type': 'command_execution', 'text': f'#{i}'} for i in range(n)]

    def test_scan_reads_from_the_first_item_on_a_newest_first_server(self):
        stub = self.stub(self.items(150))
        got = self.m.scan(stub, 't', 150, 'activity', lambda _: False, window=200)
        self.assertEqual(([i['position'] for i in got][:3], len(got)), ([0, 1, 2], 150))
        self.assertEqual(stub.args[1]['afterPosition'], -1)   # detected from the reply, then from the start
        self.m.scan(stub, 't', 150, 'activity', lambda _: False, window=200)
        self.assertEqual(stub.args[-2]['afterPosition'], -1)   # remembered for the session

    def test_scan_on_an_older_server_reads_from_the_start_without_minus_one(self):
        stub = self.stub(self.items(150), newest_first=False)
        got = self.m.scan(stub, 't', 150, 'activity', lambda _: False, window=200)
        self.assertEqual((got[0]['position'], len(got)), (0, 150))
        self.assertTrue(all(a.get('afterPosition') != -1 for a in stub.args))

    def test_a_transient_failure_is_reported_not_reinterpreted(self):
        stub = self.stub(self.items(150), fail_first=self.m.ToolFailure('tool_error', 'temporarily unavailable'))
        with self.assertRaises(self.m.ToolFailure):
            self.m.scan(stub, 't', 150, 'activity', lambda _: False, window=200)
        got = self.m.scan(stub, 't', 150, 'activity', lambda _: False, window=200)   # recovered: whole thread
        self.assertEqual((got[0]['position'], len(got)), (0, 150))

    def test_monitor_launch_cut_off_at_the_item_cap(self):
        text = json.dumps({'toolName': 'Monitor', 'input': {'command': 'x'}, 'output': {'taskId': 'mon9', 'timeoutMs': 1}}, indent=2)
        self.assertTrue(self.m.launches({'type': 'dynamic_tool', 'text': text[:-12]}, 'mon9'))
        self.assertFalse(self.m.launches({'type': 'dynamic_tool', 'text': json.dumps(
            {'toolName': 'TaskOutput', 'input': {'task_id': 'mon9'}})}, 'mon9'))
        self.assertTrue(self.m.launches({'type': 'command_execution', 'text':
                                         '$ sleep 9\nCommand running in background with ID: bg1. Output is …'}, 'bg1'))
        self.assertFalse(self.m.launches({'type': 'command_execution', 'text': '$ cat bg1.output'}, 'bg1'))


class UnlimitedCapTest(UsageCase):
    """v0.9.0: T3CTL_MAX_RUNNING=0 is truly unlimited; positive/default caps and bad-value fail-closed stay intact."""

    def setUp(self):
        super().setUp()
        self.server.state.projects = [{
            'id': 'project', 'title': 'repo', 'workspaceRoot': '/r',
            'defaultModelSelection': {'instanceId': 'codex', 'model': 'test'},
        }]
        # Add a [test] thread parked only on a PR watch, plus a foreign running thread.
        self.add_thread({
            'id': 'parked-pr', 'title': '[test] parked on PR',
            'pullRequests': [{'number': 42, 'state': 'open', 'watching': True}],
            'pendingBackgroundTasks': [{'taskId': 'pull-request-watch:github.com/org/repo#42',
                                        'kind': 'monitor', 'awaited': False}],
            'runs': [{'id': 'r-pr', 'status': 'waiting', 'userMessageId': 'm-pr'}],
        })
        self.add_thread({
            'id': 'foreign-run', 'title': 'Somebody else',
            'runs': [{'id': 'r-for', 'status': 'running', 'userMessageId': 'm-for'}],
        })

    def test_zero_allows_first_and_subsequent_launches_without_count_gate(self):
        # Remove the seeded running thread first: v0.8.0 rejected even the first launch at 0.
        del self.server.state.threads[DEEP]
        calls_before = len(self.mcp_calls())
        first = self.run_cli('new', 'project', 'first task', env={'T3CTL_MAX_RUNNING': '0'})
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertTrue(json.loads(first.stdout)['threadId'])
        # No count gate on `new` when unlimited: no t3_thread_list call was made to count slots.
        self.assertFalse(any(t == 't3_thread_list' for t, _ in self.mcp_calls()[calls_before:]))

        # Launching additional concurrent threads while prior ones are still running also succeeds.
        for i in range(4):
            res = self.run_cli('new', 'project', f'task {i}', env={'T3CTL_MAX_RUNNING': '0'})
            self.assertEqual(res.returncode, 0, res.stderr)

    def test_slots_in_unlimited_mode_reports_real_running_and_parked_counts(self):
        # DEEP is awaiting a background command (counts as 1 running); parked-pr is PR-watch-only (1 parked);
        # foreign-run is untagged (not counted).
        out = self.run_cli('slots', env={'T3CTL_MAX_RUNNING': '0'})
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(json.loads(out.stdout), {
            'running': 1, 'limit': 0, 'free': None, 'unlimited': True,
            'parkedOnPullRequestWatch': 1,
        })
        # After launching another tagged thread at 0, slots reflects the updated running count.
        launched = self.run_cli('new', 'project', 'extra work', env={'T3CTL_MAX_RUNNING': '0'})
        self.assertEqual(launched.returncode, 0, launched.stderr)
        out2 = self.run_cli('slots', env={'T3CTL_MAX_RUNNING': '0'})
        self.assertEqual(out2.returncode, 0, out2.stderr)
        self.assertEqual(json.loads(out2.stdout), {
            'running': 2, 'limit': 0, 'free': None, 'unlimited': True,
            'parkedOnPullRequestWatch': 1,
        })

    def test_default_empty_and_positive_caps_preserve_behavior_and_slots_shape(self):
        env_unset = {k: v for k, v in self.env.items() if k != 'T3CTL_MAX_RUNNING'}
        res_unset = subprocess.run(['bash', CLI, 'slots'], text=True, capture_output=True, env=env_unset, timeout=60)
        self.assertEqual(res_unset.returncode, 0, res_unset.stderr)
        self.assertEqual(json.loads(res_unset.stdout), {
            'running': 1, 'limit': 3, 'free': 2, 'parkedOnPullRequestWatch': 1,
        })
        # Empty string falls back to default 3 (never fails open).
        res_empty = self.run_cli('slots', env={'T3CTL_MAX_RUNNING': ''})
        self.assertEqual(res_empty.returncode, 0, res_empty.stderr)
        self.assertEqual(json.loads(res_empty.stdout), {
            'running': 1, 'limit': 3, 'free': 2, 'parkedOnPullRequestWatch': 1,
        })
        # Positive cap still refuses with exit 5 and byte-identical sentence.
        refused = self.run_cli('new', 'project', 'blocked', env={'T3CTL_MAX_RUNNING': '1'})
        self.assertEqual(refused.returncode, 5, refused.stderr)
        self.assertEqual(refused.stderr.strip(),
                         't3ctl: 1 [test] turns already running (limit 1) — finish or interrupt one '
                         'first, or raise T3CTL_MAX_RUNNING')

    def test_unlimited_mode_preserves_other_guardrails_and_idempotency(self):
        # 1. T3CTL_ALLOW_FULL_ACCESS=0 still blocks --full-access.
        blocked_fa = self.run_cli('new', 'project', 'x', '--full-access',
                                  env={'T3CTL_MAX_RUNNING': '0', 'T3CTL_ALLOW_FULL_ACCESS': '0'})
        self.assertEqual(blocked_fa.returncode, 1)
        self.assertIn('disabled on this deployment', blocked_fa.stderr)

        # 2. T3CTL_DENY_ORIGINS still blocks denied lanes.
        blocked_orig = self.run_cli('new', 'project', 'x', env={
            'T3CTL_MAX_RUNNING': '0', 'T3CTL_DENY_ORIGINS': 'webhook:auto-demo',
            'HERMES_SESSION_PLATFORM': 'webhook', 'HERMES_SESSION_CHAT_ID': 'webhook:auto-demo:d1',
        })
        self.assertEqual(blocked_orig.returncode, 1)
        self.assertIn('not available from this lane', blocked_orig.stderr)

        # 3. T3CTL_DEFAULT_MODE still prevents --mode override.
        blocked_mode = self.run_cli('new', 'project', 'x', '--mode', 'approval-required', env={
            'T3CTL_MAX_RUNNING': '0', 'T3CTL_ALLOW_FULL_ACCESS': '1', 'T3CTL_DEFAULT_MODE': 'full-access',
        })
        self.assertEqual(blocked_mode.returncode, 1)
        self.assertIn('fixes the mode of new threads', blocked_mode.stderr)

        # 4. --dispatch-id idempotency still returns the same thread/message without re-sending.
        dispatched_before = len(self.server.state.dispatched)
        first = self.run_cli('new', 'project', 'idempotent task', '--dispatch-id', 'unlim-idem-001',
                             env={'T3CTL_MAX_RUNNING': '0'})
        self.assertEqual(first.returncode, 0, first.stderr)
        r1 = json.loads(first.stdout)
        after_first = len(self.server.state.dispatched)
        replay = self.run_cli('new', 'project', 'idempotent task', '--dispatch-id', 'unlim-idem-001',
                              env={'T3CTL_MAX_RUNNING': '0'})
        self.assertEqual(replay.returncode, 0, replay.stderr)
        r2 = json.loads(replay.stdout)
        self.assertEqual((r2['threadId'], r2['messageId']), (r1['threadId'], r1['messageId']))
        self.assertEqual(len(self.server.state.dispatched), after_first)
        self.assertGreater(after_first, dispatched_before)

    def test_bad_max_running_values_fail_closed_and_dispatch_nothing(self):
        # Even with zero running tagged threads, invalid values must never fail open.
        del self.server.state.threads[DEEP]
        bad_values = ['-1', '-0', '+1', 'abc', 'unlimited', 'null', '1.5', '00', '01', ' 0', '0 ', ' ']
        for bad in bad_values:
            with self.subTest(bad=bad):
                before = len(self.server.state.dispatched)
                new_res = self.run_cli('new', 'project', 'should fail', env={'T3CTL_MAX_RUNNING': bad})
                self.assertEqual(new_res.returncode, 1, (bad, new_res.stdout, new_res.stderr))
                self.assertIn('invalid T3CTL_MAX_RUNNING', new_res.stderr)
                self.assertEqual(len(self.server.state.dispatched), before)

                slots_res = self.run_cli('slots', env={'T3CTL_MAX_RUNNING': bad})
                self.assertEqual(slots_res.returncode, 1, (bad, slots_res.stdout, slots_res.stderr))
                self.assertIn('invalid T3CTL_MAX_RUNNING', slots_res.stderr)

        # --json-errors emits structured JSON error for invalid T3CTL_MAX_RUNNING too.
        js = self.run_cli('--json-errors', 'slots', env={'T3CTL_MAX_RUNNING': '-1'})
        self.assertEqual(js.returncode, 1)
        err = json.loads(js.stderr.strip().splitlines()[-1])['error']
        self.assertEqual((err['code'], err['exit']), ('error', 1))
        self.assertIn('invalid T3CTL_MAX_RUNNING', err['message'])


if __name__ == '__main__':
    unittest.main()
