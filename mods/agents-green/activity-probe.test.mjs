import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile, mkdtemp, mkdir, writeFile, chmod, symlink, rm, utimes } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';

const source = await readFile(new URL('./activity-probe.js', import.meta.url), 'utf8');
const { probe, PROGRAM, autoTargets, refreshActivity, syncActivityTarget } = await import(`data:text/javascript;base64,${Buffer.from(source).toString('base64')}`);

test('remote exec is fixed and results are sanitized', async () => {
  let args;
  const exec = async (...a) => { args = a; return { code: 0, stdout: 'active:3\n', stderr: 'secret' }; };
  assert.equal(await probe(exec, 'remote'), 'Active: 3');
  assert.deepEqual(args, ['/usr/bin/python3', ['-I', '-c', PROGRAM], { on: 'remote' }]);
  assert.equal(await probe(exec, null), 'Remote required');
  assert.equal(await probe(async () => ({ code: 0, stdout: 'secret', stderr: 'secret' }), 'remote'), 'Bad reply');
  assert.equal(await probe(async () => ({ code: 1, stdout: 'active:3', stderr: 'secret' }), 'remote'), 'Command failed');
  assert.equal(await probe(async () => ({ code: 0, stdout: 'error\n' }), 'remote'), 'Feed rejected');
  assert.equal(await probe(async () => { throw Error('secret'); }, 'remote'), 'Remote error');
  const calls = [];
  assert.equal(await probe(async (...args) => {
    calls.push(args);
    if (calls.length === 1) throw Error('secret');
    return { code: 0, stdout: 'probe-ok\n', stderr: 'secret' };
  }, 'remote'), 'Reader blocked');
  assert.deepEqual(calls, [
    ['/usr/bin/python3', ['-I', '-c', PROGRAM], { on: 'remote' }],
    ['/usr/bin/python3', ['-I', '-c', 'print("probe-ok")'], { on: 'remote' }],
  ]);
  assert.equal(await probe(async () => ({ code: 0, stdout: 'no-feed\n' }), 'remote'), 'No feed');
  assert.equal(await probe(async () => ({ code: 0, stdout: 'ambiguous\n' }), 'remote'), 'Multiple feeds');
});

test('automatic polling scopes targets, does not overlap, and drops stale replies', async () => {
  const agents = [{ address: 'debian/t1' }, { address: 'debian/t2' }, { address: 'other/t1' }];
  const terminals = [
    { address: 'debian/t1', state: 'live', pid: 11, foreground: { pid: 12 } },
    { address: 'debian/t2', state: 'live', pid: 13 },
    { address: 'other/t1', state: 'live', pid: 14 },
  ];
  const target = autoTargets('debian', agents, terminals);
  assert.deepEqual(target, { on: 'debian', cards: [['debian/t1', [12, 11]], ['debian/t2', [13]]] });
  const state = {};
  const getTarget = () => current;
  let current = target, resolve, calls = 0;
  const exec = () => { calls++; return new Promise(done => { resolve = done; }); };
  const pending = refreshActivity(state, getTarget, exec);
  assert.equal(await refreshActivity(state, getTarget, exec), false);
  assert.equal(calls, 1);
  current = null;
  resolve({ code: 0, stdout: '[{"active":1,"items":[{"name":"explore","state":"running","step":"read"}],"terminal":0}]' });
  assert.equal(await pending, false);
  assert.equal(state.result, undefined);
  current = target;
  assert.equal(await refreshActivity(state, getTarget, async () => ({ code: 0, stdout: '[{"active":1,"items":[{"name":"explore","state":"running","step":"read"}],"terminal":1}]' })), true);
  assert.deepEqual(Object.keys(state.result), ['debian/t2']);
  assert.equal(await refreshActivity(state, getTarget, async () => ({ code: 0, stdout: 'no-feed' })), true);
  assert.equal(state.result, undefined);
});

test('one refresh keeps two simultaneous sessions on their own cards', async () => {
  const state = {};
  const target = { on: 'debian', cards: [['debian/t1', [12]], ['debian/t2', [13]]] };
  const rows = [
    { terminal: 0, active: 1, items: [{ name: 'first', state: 'running', step: 'starting' }] },
    { terminal: 1, active: 1, items: [{ name: 'second', state: 'waiting', step: '' }] },
  ];
  const reply = list => async () => ({ code: 0, stdout: JSON.stringify(list) });
  assert.equal(await refreshActivity(state, () => target, reply(rows)), true);
  assert.equal(state.result['debian/t1'].items[0].name, 'first');
  assert.equal(state.result['debian/t2'].items[0].name, 'second');
  assert.equal(await refreshActivity(state, () => target, reply(rows.slice(1))), true);
  assert.equal(state.result['debian/t1'], undefined);
  assert.equal(state.result['debian/t2'].items[0].name, 'second');
  assert.equal(await refreshActivity(state, () => target, reply([rows[0], rows[0]])), true);
  assert.equal(state.result, undefined);
  assert.equal(state.message, 'Bad reply');
  const unsafe = { ...rows[0], items: [{ ...rows[0].items[0], step: 'Question: synthetic text?' }] };
  await refreshActivity(state, () => target, reply([unsafe]));
  assert.equal(state.result, undefined);
  assert.equal(state.message, 'Bad reply');
});

test('oversized scans report a visible limit without issuing an oversized command', async () => {
  const agents = Array.from({ length: 33 }, (_, i) => ({ address: `deb/t${i}`, state: 'live', pid: i + 1 }));
  const target = autoTargets('deb', agents, agents);
  const state = {};
  let commands = 0;
  assert.equal(await refreshActivity(state, () => target, () => { commands++; }), true);
  assert.equal(commands, 0);
  assert.equal(state.message, 'Subagent scan limit reached');
  await refreshActivity(state, () => autoTargets('deb', agents.slice(0, 1), agents), async () => ({ code: 0, stdout: 'scan-limit\n' }));
  assert.equal(state.result, undefined);
  assert.equal(state.message, 'Subagent scan limit reached');
});

test('leaving and returning to the same view invalidates cached and in-flight activity', async () => {
  const state = {}, target = { on: 'debian', cards: [['debian/t1', [12]]] };
  let current = target;
  const getTarget = () => current;
  const response = { code: 0, stdout: '[{"active":1,"items":[],"terminal":0}]' };
  await refreshActivity(state, getTarget, async () => response);
  assert.equal(state.result['debian/t1'].active, 1);
  let finish;
  const pending = refreshActivity(state, getTarget, () => new Promise(resolve => { finish = resolve; }));
  syncActivityTarget(state, current = null);
  syncActivityTarget(state, current = target);
  assert.equal(state.result, undefined);
  finish(response);
  assert.equal(await pending, false);
  assert.equal(state.result, undefined);
  assert.equal(await refreshActivity(state, getTarget, async () => response), true);
  assert.equal(state.result['debian/t1'].active, 1);
});

test('details use a bounded three-field reply', async () => {
  const item = { name: 'explore', state: 'running', step: 'Reading files' };
  const exec = async () => ({ code: 0, stdout: JSON.stringify({ active: 1, items: [item] }) });
  assert.deepEqual(await probe(exec, 'remote', true), { active: 1, items: [item] });
  assert.equal(await probe(exec, 'remote'), 'Bad reply');
  for (const invalid of [{ ...item, extra: 'private' }, { ...item, step: '\u001b[0m' }, { ...item, state: 'completed' }]) {
    const reply = async () => ({ code: 0, stdout: JSON.stringify({ active: 1, items: [invalid] }) });
    assert.equal(await probe(reply, 'remote', true), 'Bad reply');
  }
});

test('details reject a seventeenth row and overlong or bidi step text', async () => {
  const row = { name: 'explorer', state: 'running', step: 'Checking' };
  const reply = (items) => probe(async () => ({
    code: 0, stdout: JSON.stringify({ active: items.length, items }),
  }), 'remote', true);
  const capped = Array(16).fill(row);
  assert.deepEqual(await reply(capped), { active: 16, items: capped });
  assert.equal(await reply([...capped, row]), 'Bad reply');
  assert.equal(await reply([{ ...row, step: 'x'.repeat(161) }]), 'Bad reply');
  assert.equal(await reply([{ ...row, step: 'x\u202ey' }]), 'Bad reply');
});

test('isolated snapshots are bounded, private, live and unambiguous', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'herdr-probe-test-'));
  try {
    const root = join(scratch, 'profile');
    const sessions = join(root, 'desktop', 'sessions');
    const run = (...args) => spawnSync('/usr/bin/python3', ['-I', '-c', PROGRAM.replace('"/tmp/herdr-neon-green-probe-" + str(uid)', JSON.stringify(root)), ...args], { encoding: 'utf8' });
    assert.equal(run().stdout.trim(), 'no-feed');
    await mkdir(sessions, { recursive: true, mode: 0o700 });
    const snapshot = { schema: 'gentle-shell.desktop-feed/v1', identity: { pid: process.pid, agentDir: root }, agents: { active: 2 } };
    const file = join(sessions, 'one.json');
    await writeFile(file, JSON.stringify(snapshot), { mode: 0o600 });
    assert.equal(run().stdout.trim(), 'no-feed');
    const ownerDir = join(root, 'desktop', 'inbox', 'one');
    await mkdir(ownerDir, { recursive: true, mode: 0o700 });
    const owner = join(ownerDir, '.owner');
    await writeFile(owner, JSON.stringify({ pid: process.pid }), { mode: 0o600 });
    assert.equal(run().stdout.trim(), 'active:2');
    await writeFile(file, JSON.stringify({ ...snapshot, agents: { active: 2, items: [
      { name: 'explorer', state: 'running', step: '\u001b[32mReading files\u001b[0m', model: 'omit' },
      { name: 'verifier', state: 'waiting', step: '' },
      { name: 'finished', state: 'completed', step: 'omit' },
    ] } }));
    const details = run('details');
    assert.equal(details.status, 0);
    assert.equal(details.stderr, '');
    assert.equal(details.stdout, '{"active": 2, "items": [{"name": "explorer", "state": "running", "step": "Reading files"}, {"name": "verifier", "state": "waiting", "step": ""}]}\n');
    assert.equal(run().stdout, 'active:2\n');
    const matched = run('details', JSON.stringify([[99999999], [process.pid]]));
    assert.equal(matched.status, 0);
    assert.equal(matched.stderr, '');
    assert.deepEqual(JSON.parse(matched.stdout), { ...JSON.parse(details.stdout), terminal: 1 });
    for (const pids of [[[99999999]], [[process.pid], [process.pid]]]) {
      assert.equal(run('details', JSON.stringify(pids)).stdout, 'unmatched\n');
    }
    await utimes(owner, new Date(1000), new Date(1000));
    assert.equal(run().stdout.trim(), 'no-feed');
    await utimes(owner, new Date(), new Date());
    await writeFile(owner, JSON.stringify({ pid: 99999999 }));
    assert.equal(run().stdout.trim(), 'no-feed');
    await writeFile(owner, JSON.stringify({ pid: process.pid }));
    await writeFile(file, JSON.stringify({ ...snapshot, agents: { active: -1 } }));
    assert.equal(run().stdout.trim(), 'error');
    await writeFile(file, JSON.stringify({ ...snapshot, identity: { ...snapshot.identity, pid: 99999999 } }));
    assert.equal(run().stdout.trim(), 'no-feed');
    await writeFile(file, JSON.stringify(snapshot));
    await mkdir(join(root, 'desktop', 'inbox', 'two'), { mode: 0o700 });
    await writeFile(join(root, 'desktop', 'inbox', 'two', '.owner'), JSON.stringify({ pid: process.pid }), { mode: 0o600 });
    await writeFile(join(sessions, 'two.json'), JSON.stringify(snapshot), { mode: 0o600 });
    assert.equal(run().stdout.trim(), 'ambiguous');
    await rm(join(sessions, 'two.json'));
    await chmod(file, 0o644);
    assert.equal(run().stdout.trim(), 'error');
    await chmod(file, 0o600);
    await symlink(file, join(sessions, 'link.json'));
    assert.equal(run().stdout.trim(), 'error');
  } finally { await rm(scratch, { recursive: true, force: true }); }
});

test('standard and custom roots return separate live feeds without private step text', async () => {
  const home = await mkdtemp(join(tmpdir(), 'herdr-probe-roots-'));
  try {
    const bundle = join(home, '.gentle-shell', 'agent');
    const linked = join(home, '.pi', 'agent');
    const custom = join(home, 'custom');
    const cards = JSON.stringify([[process.pid], [process.ppid]]);
    const program = PROGRAM.replace('"/tmp/herdr-neon-green-probe-" + str(uid)', JSON.stringify(join(home, 'unused')));
    const run = () => spawnSync('/usr/bin/python3', ['-I', '-c', program, 'sessions', cards], {
      encoding: 'utf8', env: { HOME: home }, timeout: 3000,
    });
    const add = async (root, id, pid, name, step) => {
      const parent = join(root, 'desktop');
      await mkdir(join(parent, 'sessions'), { recursive: true, mode: 0o700 });
      await chmod(root, 0o755);
      await mkdir(join(parent, 'inbox', id), { recursive: true, mode: 0o700 });
      await writeFile(join(parent, 'inbox', id, '.owner'), JSON.stringify({ pid }), { mode: 0o600 });
      await writeFile(join(parent, 'sessions', `${id}.json`), JSON.stringify({
        schema: 'gentle-shell.desktop-feed/v1', identity: { pid, agentDir: root },
        agents: { active: 1, items: [{ name, state: 'running', step }] },
        todo: { progress: { done: 1, total: 3 }, items: [{ title: 'Private task' }] },
        jobs: { running: [{ label: 'Private command' }], recent: [] },
        pendingQuestion: { kind: 'consent', question: 'Private question' },
      }), { mode: 0o600 });
    };
    const verify = expected => {
      const result = run();
      assert.equal(result.status, 0);
      assert.equal(result.stderr, '');
      assert.deepEqual(JSON.parse(result.stdout), expected);
    };
    const context = { attention: 'approval', todos: { done: 1, total: 3 }, jobs: { running: 1, recent: 0 } };
    const first = { terminal: 0, active: 1, items: [{ name: 'first', state: 'running', step: 'starting' }], context };
    const second = { terminal: 1, active: 1, items: [{ name: 'second', state: 'running', step: '' }], context };
    await add(bundle, 'one', process.pid, 'first', 'starting');
    await add(linked, 'two', process.ppid, 'second', 'error: private diagnostic');
    verify([first, second]);
    const firstPath = join(bundle, 'desktop', 'sessions', 'one.json');
    const original = await readFile(firstPath, 'utf8');
    await writeFile(firstPath, JSON.stringify({ ...JSON.parse(original),
      pendingQuestion: { kind: 'questionnaire', question: 'Never publish this' },
      todo: { progress: { done: 999999, total: 900000 } },
    }));
    verify([{ ...first, context: { ...context, attention: 'question', todos: { done: 10000, total: 10000 } } }, second]);
    await writeFile(firstPath, original);
    await add(custom, 'custom', process.pid, 'custom', 'grep');
    const config = join(home, '.config', 'herdr-app');
    await mkdir(config, { recursive: true, mode: 0o700 });
    await writeFile(join(config, 'gentle-shell-roots.json'), JSON.stringify(['~/custom']), { mode: 0o600 });
    verify([second]); // The two feeds using the same card are ambiguous, not merged.
    const one = join(bundle, 'desktop', 'sessions', 'one.json');
    await writeFile(one, JSON.stringify({ schema: 'gentle-shell.desktop-feed/v1',
      identity: { pid: process.pid, agentDir: bundle }, agents: {} }));
    verify([second]); // An invalid payload does not erase a validated parent identity.
    await rm(one);
    verify([{ terminal: 0, active: 1, items: [{ name: 'custom', state: 'running', step: 'grep' }], context }, second]);
  } finally { await rm(home, { recursive: true, force: true }); }
});

test('enumeration visits at most 65 entries', async () => {
  const scratch = await mkdtemp(join(tmpdir(), 'herdr-probe-limit-'));
  try {
    const root = join(scratch, 'profile');
    const sessions = join(root, 'desktop', 'sessions');
    await mkdir(sessions, { recursive: true, mode: 0o700 });
    for (let i = 0; i < 256; i++) await writeFile(join(sessions, `${i}.json`), '{}', { mode: 0o600 });
    const instrument = `\nimport sys, atexit\nvisited = [0]\noriginal_listdir = os.listdir\ndef listdir(*args):\n    result = original_listdir(*args)\n    visited[0] += len(result)\n    return result\nos.listdir = listdir\noriginal_scandir = os.scandir\nclass Counted:\n    def __init__(self, it): self.it = it\n    def __enter__(self): return self\n    def __exit__(self, *args): self.it.close()\n    def __iter__(self): return self\n    def __next__(self):\n        entry = next(self.it)\n        visited[0] += 1\n        return entry\ndef scandir(*args): return Counted(original_scandir(*args))\nos.scandir = scandir\natexit.register(lambda: print(visited[0], file=sys.stderr))\n`;
    const program = PROGRAM.replace('uid = os.geteuid()', instrument + '\nuid = os.geteuid()').replace('"/tmp/herdr-neon-green-probe-" + str(uid)', JSON.stringify(root));
    const result = spawnSync('/usr/bin/python3', ['-I', '-c', program], { encoding: 'utf8' });
    assert.equal(result.status, 0);
    assert.equal(result.stdout, 'error\n');
    assert.equal(result.stderr, '65\n');
    const multiProgram = program.replace(
      "home = os.path.expanduser('~').rstrip('/')", `home = ${JSON.stringify(scratch)}`,
    );
    const multiResult = spawnSync('/usr/bin/python3', ['-I', '-c', multiProgram, 'sessions', '[[1]]'], { encoding: 'utf8' });
    assert.equal(multiResult.status, 0);
    assert.equal(multiResult.stdout, 'scan-limit\n');
    assert.equal(multiResult.stderr, '65\n');
  } finally { await rm(scratch, { recursive: true, force: true }); }
});
