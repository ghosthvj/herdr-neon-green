import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { AGENT_DIRS, CREDITS_URL, REMOTE_PROBE, count, creditColor, creditName, creditNumbers, creditPercent, creditPercentText, creditsFromUsage, creditsLabel, creditsTooltip, due, fetchCredits, machineOrder, nanKey, nanKeyFrom, openUrlArgv, pythonOrder, remoteCredits, sameCredits } from './nan-credits.js';

test('count groups thousands', () => {
  assert.equal(count(14000), '14,000');
  assert.equal(count(3210.4), '3,210');
  assert.equal(count(0), '0');
});

test('the key is the stored nan provider api key, never a !command', () => {
  assert.equal(nanKeyFrom({ nan: { type: 'api_key', key: 'sk-test' } }), 'sk-test');
  assert.equal(nanKeyFrom({ NAN: { key: 'sk-upper' } }), 'sk-upper');
  assert.equal(nanKeyFrom({ nan: { key: '!security find-generic-password' } }), null);
  assert.equal(nanKeyFrom({ other: { key: 'sk-other' } }), null);
  assert.equal(nanKeyFrom({ nan: { key: '' } }), null);
  assert.equal(nanKeyFrom(null), null);
});

test('the first agent folder with a key wins and a missing one is skipped', async () => {
  const read = async (path) => {
    if (path.endsWith(`${AGENT_DIRS[0]}/auth.json`)) return null;
    return JSON.stringify({ nan: { type: 'api_key', key: 'sk-pi' } });
  };
  assert.equal(await nanKey(read, '/home/ana'), 'sk-pi');
  assert.equal(await nanKey(async () => '{not json', '/home/ana'), null);
  assert.equal(await nanKey(async () => { throw Error('no'); }, '/home/ana'), null);
});

test('the usage answer keeps the billing-period credits', () => {
  const c = creditsFromUsage({ credits: { allowance: 14000, used: 3210, remaining: 10790, pack_credits: 500, frozen: false, period_end: '2026-12-20T00:00:00Z' } });
  assert.equal(c.used, 3210);
  assert.equal(c.allowance, 14000);
  assert.equal(c.remaining, 10790);
  assert.equal(c.packs, 500);
  assert.equal(c.frozen, false);
  assert.equal(c.renews, '2026-12-20T00:00:00Z');
  assert.equal(creditsFromUsage({}), null);
  assert.equal(creditsFromUsage({ credits: { used: 1 } }), null);
});

test('remaining is derived when the payload omits it', () => {
  assert.equal(creditsFromUsage({ credits: { allowance: 14000, used: 14000 } }).remaining, 0);
});

test('the row reads used of allowance, names the state and sizes the bar', () => {
  const c = creditsFromUsage({ credits: { allowance: 14000, used: 5640, remaining: 8360, period_end: '2026-12-20T00:00:00Z' } });
  assert.equal(creditName(c), 'NaN');
  assert.equal(creditNumbers(c), '5,640 / 14,000');
  assert.equal(creditPercent(c), 40.3);
  assert.equal(creditsLabel(c), 'NaN 5,640 / 14,000');
  assert.equal(creditsTooltip(c), 'NaN credits: 5,640 of 14,000 used this period · 8,360 left · renews 2026-12-20');
  const spent = creditsFromUsage({ credits: { allowance: 14000, used: 14000, remaining: 0, pack_credits: 200, frozen: true } });
  assert.equal(creditName(spent), 'NaN', 'the label never grows: the bar colour tells the state');
  assert.equal(creditPercent(spent), 100);
  assert.equal(creditsTooltip(spent), 'NaN credits: 14,000 of 14,000 used this period · 0 left · 200 in packs · frozen');
});

test('the bar colour holds green up to half, then runs yellow -> orange -> red', () => {
  assert.equal(creditColor(0), '#39FF14');
  assert.equal(creditColor(40.3), '#39FF14', '40 % stays green');
  assert.equal(creditColor(50), '#39FF14');
  assert.equal(creditColor(60), '#9CF30A');
  assert.equal(creditColor(70), '#FFE600');
  assert.equal(creditColor(85), '#FF8A00');
  assert.equal(creditColor(100), '#FF3B6B');
  assert.equal(creditColor(-5), '#39FF14');
  assert.equal(creditColor(140), '#FF3B6B');
  assert.equal(creditColor(NaN), '#39FF14');
  assert.equal(creditColor(70, { accent: '#00FF00', blocked: '#FFFF00', ansi1: '#FF0000' }), '#FFFF00');
  assert.equal(creditColor(100, { accent: '#00FF00', blocked: '#FFFF00', ansi1: '#FF0000' }), '#FF0000');
});

test('creditPercent stays inside 0..100 with one decimal', () => {
  assert.equal(creditPercent({ allowance: 3, used: 1 }), 33.3);
  assert.equal(creditPercent({ allowance: 14000, used: 20000, remaining: 0 }), 100);
  assert.equal(creditPercent({ allowance: 0, used: 0 }), 0);
  assert.equal(creditPercent({ allowance: 0, used: 7 }), 100);
});

test('the figure at the end of the bar is the rounded percentage', () => {
  assert.equal(creditPercentText({ allowance: 14000, used: 5640 }), '40%');
  assert.equal(creditPercentText({ allowance: 14000, used: 6300 }), '45%');
  assert.equal(creditPercentText({ allowance: 3, used: 1 }), '33%');
  assert.equal(creditPercentText({ allowance: 0, used: 0 }), '0%');
  assert.equal(creditPercentText({ allowance: 100, used: 100, remaining: 0 }), '100%');
});

test('the usage call asks for today only with the bearer key', async () => {
  let seen;
  const fetchImpl = async (url, init) => { seen = { url, init }; return { ok: true, json: async () => ({ credits: { allowance: 10, used: 4 } }) }; };
  const c = await fetchCredits(fetchImpl, 'sk-test', new Date('2026-12-20T15:00:00Z'));
  assert.equal(seen.url, 'https://api.nan.builders/v1/usage?start_date=2026-12-20&end_date=2026-12-20');
  assert.deepEqual(seen.init, { headers: { Authorization: 'Bearer sk-test' } });
  assert.equal(c.used, 4);
  assert.equal(await fetchCredits(async () => ({ ok: false }), 'sk-test'), null);
});

test('an equal reading is not a change, a different one is', () => {
  const a = creditsFromUsage({ credits: { allowance: 0, used: 0, remaining: 0, frozen: true } });
  assert.equal(a.frozen, true);
  assert.equal(sameCredits(a, { ...a, at: a.at + 1 }), true);
  assert.equal(sameCredits(a, { ...a, used: 1 }), false);
  assert.equal(sameCredits(null, a), false);
});

test('only one question goes out per interval, whichever copy asks', () => {
  const t0 = 1_000_000;
  assert.equal(due(t0), true);
  assert.equal(due(t0 + 30_000), false);
  assert.equal(due(t0 + 55_000), true);
  assert.equal(due(t0 + 60_000), false);
  assert.equal(due(t0 + 120_000), true);
});

test('the credits block opens the NaN dashboard with each platform launcher', () => {
  assert.equal(CREDITS_URL, 'https://cloud.nan.builders/dashboard');
  assert.deepEqual(openUrlArgv(CREDITS_URL, 'windows'), { command: 'cmd', args: ['/c', 'start', '', 'https://cloud.nan.builders/dashboard'] });
  assert.deepEqual(openUrlArgv(CREDITS_URL, 'macos'), { command: 'open', args: ['https://cloud.nan.builders/dashboard'] });
  assert.deepEqual(openUrlArgv(CREDITS_URL, 'linux'), { command: 'xdg-open', args: ['https://cloud.nan.builders/dashboard'] });
  assert.deepEqual(openUrlArgv(CREDITS_URL, undefined), { command: 'xdg-open', args: [CREDITS_URL] });
});

test('machines are asked with the working route first, this computer left out', () => {
  assert.deepEqual(machineOrder(['vps', 'dev', null, '', 'dev'], null), ['vps', 'dev']);
  assert.deepEqual(machineOrder(['vps', 'dev'], 'dev'), ['dev', 'vps']);
  assert.deepEqual(machineOrder(['vps'], 'gone'), ['vps']);
  assert.deepEqual(machineOrder(['vps'], null), ['vps']);
  assert.deepEqual(machineOrder([], 'dev'), []);
  assert.deepEqual(pythonOrder(null), ['python3', 'python']);
  assert.deepEqual(pythonOrder('python'), ['python', 'python3']);
});

test('remoteCredits runs the probe on the machine through herdr-core', async () => {
  const payload = JSON.stringify({ allowance: 14000, used: 3210, remaining: 10790, pack_credits: 0, frozen: false, period_end: '2026-12-20T00:00:00Z' });
  const seen = [];
  const run = async (cmd, args, options) => { seen.push({ cmd, args, options }); return { code: 0, stdout: payload + '\n', stderr: '' }; };
  const found = await remoteCredits(run, ['vps', 'dev'], { machine: 'dev', python: 'python' });
  assert.equal(found.credits.used, 3210);
  assert.equal(found.machine, 'dev');
  assert.equal(found.python, 'python');
  assert.equal(seen.length, 1);
  assert.equal(seen[0].cmd, 'python');
  assert.deepEqual(seen[0].args, ['-c', REMOTE_PROBE]);
  assert.equal(seen[0].options.on, 'dev');
  assert.equal(seen[0].options.timeout, 20000);
});

test('remoteCredits moves past a machine with no key or unreachable, and gives up quietly', async () => {
  const payload = JSON.stringify({ allowance: 10, used: 4 });
  const calls = [];
  const run = async (cmd, args, options) => {
    calls.push(`${options.on}:${cmd}`);
    if (options.on === 'dead') throw Error('unreachable');
    if (options.on === 'nokey') return { code: 1, stdout: '', stderr: 'nan-credits: no key' };
    if (options.on === 'garbage') return { code: 0, stdout: 'not json', stderr: '' };
    return { code: 0, stdout: payload, stderr: '' };
  };
  const found = await remoteCredits(run, ['dead', 'nokey', 'garbage', 'dev'], {});
  assert.equal(found.credits.used, 4);
  assert.equal(found.machine, 'dev');
  // An unreachable machine is not retried with the next interpreter.
  assert.equal(calls.filter((c) => c.startsWith('dead:')).length, 1);
  assert.deepEqual(calls.filter((c) => c.startsWith('nokey:')), ['nokey:python3', 'nokey:python']);
  assert.equal(await remoteCredits(async () => ({ code: 0, stdout: '{"used":1}' }), ['dev'], {}), null);
  assert.equal(await remoteCredits(async () => ({ code: 1, stdout: payload }), ['dev'], {}), null);
  assert.equal(await remoteCredits(async () => { throw Error('no'); }, ['vps'], {}), null);
  assert.equal(await remoteCredits(async () => ({ code: 0, stdout: payload }), [], {}), null);
});

const python = spawnSync('python3', ['--version']);
test('the remote probe reads the key on that machine and prints only the credits', { skip: python.status !== 0 && 'python3 not available' }, async () => {
  const { mkdtemp, mkdir, writeFile, rm } = await import('node:fs/promises');
  const { tmpdir } = await import('node:os');
  const { join } = await import('node:path');
  const { createServer } = await import('node:http');
  const dir = await mkdtemp(join(tmpdir(), 'nan-credits-'));
  const home = join(dir, 'home');
  await mkdir(join(home, '.gentle-shell/agent'), { recursive: true });
  await writeFile(join(home, '.gentle-shell/agent/auth.json'), JSON.stringify({ nan: { type: 'api_key', key: 'sk-test' } }));
  const hits = [];
  const server = createServer((req, res) => {
    hits.push({ url: req.url, auth: req.headers.authorization });
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ credits: { allowance: 14000, used: 3210, remaining: 10790, frozen: false, period_end: '2026-12-20T00:00:00Z' } }));
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const port = server.address().port;
  // spawn, not spawnSync: the fake endpoint runs in this same process and has to
  // answer while the probe waits.
  const run = (env) => new Promise((resolve) => {
    const child = spawn('python3', ['-c', REMOTE_PROBE], { env: { PATH: process.env.PATH, HOME: home, ...env } });
    let stdout = '', stderr = '';
    child.stdout.on('data', (chunk) => { stdout += chunk; });
    child.stderr.on('data', (chunk) => { stderr += chunk; });
    child.on('close', (status) => resolve({ status, stdout, stderr }));
  });
  try {
    const ok = await run({ NAN_USAGE_URL: `http://127.0.0.1:${port}/v1/usage` });
    assert.equal(ok.status, 0, ok.stderr);
    assert.equal(ok.stdout.includes('sk-test'), false, 'the probe must not print the key');
    const c = creditsFromUsage({ credits: JSON.parse(ok.stdout) });
    assert.equal(c.used, 3210);
    assert.equal(c.allowance, 14000);
    assert.equal(hits.length, 1);
    assert.equal(hits[0].auth, 'Bearer sk-test');
    const day = new Date().toISOString().slice(0, 10);
    assert.equal(hits[0].url, `/v1/usage?start_date=${day}&end_date=${day}`);
    const noKey = await new Promise((resolve) => {
      const child = spawn('python3', ['-c', REMOTE_PROBE], { env: { PATH: process.env.PATH, HOME: dir } });
      let stdout = '';
      child.stdout.on('data', (chunk) => { stdout += chunk; });
      child.on('close', (status) => resolve({ status, stdout }));
    });
    assert.equal(noKey.status, 1);
    assert.equal(noKey.stdout, '');
    const down = await run({ NAN_USAGE_URL: 'http://127.0.0.1:1/v1/usage' });
    assert.equal(down.status, 1);
    assert.equal(down.stdout, '');
  } finally {
    server.close();
    await rm(dir, { recursive: true, force: true });
  }
});
