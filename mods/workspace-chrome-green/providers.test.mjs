import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawn, spawnSync } from 'node:child_process';
import { AGENT_DIRS, CREDITS_EAGER, CREDITS_RETRY, CREDITS_TICK, CREDITS_URL, CREDITS_URLS, REMOTE_PROBE, activeId, claudeFromUsage, codexAccount, codexFromUsage, count, creditColor, creditName, creditNumbers, creditPercent, creditPercentText, creditsFromUsage, creditsLabel, creditsTooltip, creditsUrl, creditsWait, due, fetchClaudeUsage, footerCopy, fetchCodexUsage, fetchCredits, fetchProviders, jwtAccountId, localProviders, machineOrder, nanKey, nanKeyFrom, openUrlArgv, panelNum, providersFromStore, pythonOrder, readingTitle, readingTooltip, readingsFromAnswers, remoteCredits, resetsText, sameCredits, sameReading } from './providers.js';

test('only the shape the layout marks footer draws and polls the meters', () => {
  assert.equal(footerCopy({ footer: true }), true);
  assert.equal(footerCopy({ props: { footer: true } }), true);
  assert.equal(footerCopy('{"props":{"footer":true}}'), true);
  assert.equal(footerCopy({ footer: true }, {}), true);
  assert.equal(footerCopy({}, null, undefined), false);
  assert.equal(footerCopy({ footer: false }), false);
  assert.equal(footerCopy({ footer: 'true' }), false);
  assert.equal(footerCopy({ file: '/tmp/page.html', on: 'dev' }), false);
  assert.equal(footerCopy('{not json'), false);
});

test('footerCopy walks deep, array and cyclic shapes and requires footer === true', () => {
  assert.equal(footerCopy(), false);
  assert.equal(footerCopy({ props: { footer: true } }), true);
  assert.equal(footerCopy({ pane: { props: { footer: true } } }), true);
  assert.equal(footerCopy([{ footer: true }]), true);
  assert.equal(footerCopy({ a: { b: { c: { footer: true } } } }), true);
  assert.equal(footerCopy({ footer: 1 }), false);
  assert.equal(footerCopy('footer:true'), false);
  const cyc = {}; cyc.self = cyc;
  assert.equal(footerCopy(cyc), false);
});

test('a reading waits a minute for the next question, none waits only seconds', () => {
  assert.equal(creditsWait(true, 0), CREDITS_TICK);
  assert.equal(creditsWait(true, 99), CREDITS_TICK);
  assert.equal(creditsWait(false, 0), CREDITS_RETRY);
  assert.equal(creditsWait(false, CREDITS_EAGER - 1), CREDITS_RETRY);
  assert.equal(creditsWait(false, CREDITS_EAGER), CREDITS_TICK);
});

test('a failed first attempt does not hold the next question for a whole minute', () => {
  assert.equal(due(1000000, CREDITS_TICK), true);
  assert.equal(due(1001000, CREDITS_RETRY), false);
  assert.equal(due(1005000, CREDITS_RETRY), true);
  assert.equal(due(1030000, CREDITS_TICK), false);
  assert.equal(due(1060000, CREDITS_TICK), true);
  assert.equal(due(1061000, CREDITS_TICK), false);
});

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

test('providers come from the auth store: nan api key and live oauth entries', () => {
  const now = 1_000_000;
  const providers = providersFromStore({
    nan: { type: 'api_key', key: 'sk-test' },
    'openai-codex': { type: 'oauth', access: 'codex.jwt.x', expires: now + 1000, account_id: 'acc-1' },
    anthropic: { type: 'oauth', access: 'cla.access', expires: now + 1000 },
  }, now);
  assert.deepEqual(providers.map((p) => p.id), ['nan', 'codex', 'claude']);
  assert.equal(providers[0].key, 'sk-test');
  assert.equal(providers[1].access, 'codex.jwt.x');
  assert.equal(providers[2].access, 'cla.access');
});

test('openai oauth shows codex; an openai api_key entry shows nothing', () => {
  const now = 1_000_000;
  // An `openai` OAuth entry (no codex one) is the same session: Codex tab.
  assert.deepEqual(providersFromStore({ openai: { type: 'oauth', access: 'oa', expires: now + 10 } }, now).map((p) => p.id), ['codex']);
  // Pay-per-use API keys have no usage source: not shown (S4).
  assert.deepEqual(providersFromStore({ openai: { type: 'api_key', key: 'sk-oa' }, anthropic: { type: 'api_key', key: 'sk-an' } }, now).map((p) => p.id), []);
});

test('expired oauth entries and !command keys are skipped', () => {
  const now = 1_000_000;
  assert.deepEqual(providersFromStore({ anthropic: { type: 'oauth', access: 'cla', expires: now - 1 } }, now).map((p) => p.id), []);
  assert.deepEqual(providersFromStore({ anthropic: { type: 'oauth', access: 'cla', expires: now } }, now).map((p) => p.id), []);
  assert.deepEqual(providersFromStore({ anthropic: { type: 'oauth', access: 'cla' } }, now).map((p) => p.id), ['claude'], 'no expires field: not expired');
  assert.deepEqual(providersFromStore({ nan: { key: '!security' }, 'openai-codex': { type: 'oauth', access: 'oa', expires: now + 10 } }, now).map((p) => p.id), ['codex']);
});

test('the first agent folder with providers wins and a missing one is skipped', async () => {
  const read = async (path) => {
    if (path.endsWith(`${AGENT_DIRS[0]}/auth.json`)) return null;
    return JSON.stringify({ nan: { type: 'api_key', key: 'sk-pi' } });
  };
  const found = await localProviders(read, '/home/ana');
  assert.deepEqual(found.map((p) => p.id), ['nan']);
  assert.deepEqual(await localProviders(async () => '{not json', '/home/ana'), []);
  assert.deepEqual(await localProviders(async () => { throw Error('no'); }, '/home/ana'), []);
});

test('the codex account id comes from the credential, else the JWT claim', () => {
  assert.equal(codexAccount({ account_id: 'acc-direct' }), 'acc-direct');
  assert.equal(codexAccount({ accountId: 'acc-camel' }), 'acc-camel');
  const claim = { 'https://api.openai.com/auth': { chatgpt_account_id: 'acc-jwt' } };
  const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
  assert.equal(codexAccount({ access: `h.${b64(claim)}.sig` }), 'acc-jwt');
  assert.equal(codexAccount({ access: 'not-a-jwt' }), null);
  assert.equal(codexAccount(null), null);
  // The id token works as a fallback when the access token carries no claim.
  const withId = { access: 'plain', id_token: `h.${b64(claim)}.sig` };
  assert.equal(codexAccount(withId), 'acc-jwt');
});

test('jwtAccountId decodes the chatgpt_account_id claim or gives up quietly', () => {
  const claim = { 'https://api.openai.com/auth': { chatgpt_account_id: 'acc-9' } };
  const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
  assert.equal(jwtAccountId(`h.${b64(claim)}.sig`), 'acc-9');
  assert.equal(jwtAccountId('garbage'), null);
  assert.equal(jwtAccountId(undefined), null);
  assert.equal(jwtAccountId(`h.${Buffer.from('not json').toString('base64url')}.sig`), null);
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

test('the codex answer normalises plan and its two windows', () => {
  const r = codexFromUsage({ plan_type: 'plus', rate_limit: { primary_window: { used_percent: 62.4, resets_at: '2026-02-14T21:30:00Z' }, secondary_window: { used_percent: 18 } } });
  assert.equal(r.kind, 'codex');
  assert.equal(r.plan, 'plus');
  assert.deepEqual(r.windows.map((w) => w.label), ['5 h', 'semana']);
  assert.equal(r.windows[0].pct, 62.4);
  assert.equal(r.windows[0].resets, '2026-02-14T21:30:00Z');
  assert.equal(r.windows[1].resets, null);
  // Without a primary window there is no reading.
  assert.equal(codexFromUsage({ plan_type: 'plus' }), null);
  // A missing secondary still shows the 5 h row.
  const only = codexFromUsage({ plan_type: 'pro', rate_limit: { primary_window: { used_percent: 10 } } });
  assert.deepEqual(only.windows.map((w) => w.label), ['5 h']);
});

test('the claude answer normalises its windows, opus only when reported', () => {
  const r = claudeFromUsage({ five_hour: { utilization: 37, resets_at: '2026-02-14T18:00:00Z' }, seven_day: { utilization: 12 } });
  assert.equal(r.kind, 'claude');
  assert.deepEqual(r.windows.map((w) => w.label), ['5 h', 'semana']);
  assert.equal(r.windows[0].pct, 37);
  assert.equal(r.windows[1].resets, null);
  const opus = claudeFromUsage({ five_hour: { utilization: 37 }, seven_day: { utilization: 12 }, seven_day_opus: { utilization: 3 } });
  assert.deepEqual(opus.windows.map((w) => w.label), ['5 h', 'semana', 'Opus']);
  const noWeek = claudeFromUsage({ five_hour: { utilization: 37 }, seven_day_opus: { utilization: 3 } });
  assert.deepEqual(noWeek.windows.map((w) => w.label), ['5 h', 'Opus']);
  assert.equal(claudeFromUsage({}), null);
});

test('the probe answer normalises every provider with the same functions', () => {
  const probe = readingsFromAnswers({
    nan: { credits: { allowance: 10, used: 4 } },
    codex: { plan_type: 'plus', rate_limit: { primary_window: { used_percent: 62 } } },
    claude: { five_hour: { utilization: 37 } },
  });
  assert.deepEqual(Object.keys(probe), ['nan', 'codex', 'claude']);
  assert.equal(probe.nan.kind, 'nan');
  assert.equal(probe.nan.used, 4);
  assert.equal(probe.codex.plan, 'plus');
  assert.equal(probe.claude.windows[0].label, '5 h');
  // The old single-provider shape still reads.
  const old = readingsFromAnswers({ credits: { allowance: 20, used: 5 } });
  assert.equal(old.nan.used, 5);
  assert.equal(old.codex, undefined);
  assert.deepEqual(readingsFromAnswers({}), {});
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

test('every provider runs the same colour ramp: a 91 % row is red', () => {
  assert.equal(creditColor(91), '#FF6A2B', '91 % is already inside the red span (85 -> 100)');
  assert.equal(creditColor(91, { accent: '#00FF00', blocked: '#FFFF00', ansi1: '#FF0000' }), '#FF5300');
  assert.equal(creditColor(100), '#FF3B6B', 'at 100 the red stop holds');
  assert.equal(creditColor(37), '#39FF14');
  assert.equal(creditColor(75), '#FFC700');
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

test('the codex usage call carries the bearer token and the account header', async () => {
  let seen;
  const fetchImpl = async (url, init) => { seen = { url, init }; return { ok: true, json: async () => ({ plan_type: 'plus', rate_limit: { primary_window: { used_percent: 62 } } }) }; };
  const r = await fetchCodexUsage(fetchImpl, 'oa-token', 'acc-1');
  assert.equal(seen.url, 'https://chatgpt.com/backend-api/wham/usage');
  assert.deepEqual(seen.init, { headers: { Authorization: 'Bearer oa-token', 'ChatGPT-Account-Id': 'acc-1' } });
  assert.equal(r.plan, 'plus');
  assert.equal(r.windows[0].pct, 62);
  // Without an account id the header stays out.
  await fetchCodexUsage(fetchImpl, 'oa-token', null);
  assert.deepEqual(seen.init, { headers: { Authorization: 'Bearer oa-token' } });
  assert.equal(await fetchCodexUsage(async () => ({ ok: false }), 'oa-token', 'acc-1'), null);
});

test('the claude usage call carries the bearer token and the oauth beta header', async () => {
  let seen;
  const fetchImpl = async (url, init) => { seen = { url, init }; return { ok: true, json: async () => ({ five_hour: { utilization: 37 } }) }; };
  const r = await fetchClaudeUsage(fetchImpl, 'cla-token');
  assert.equal(seen.url, 'https://api.anthropic.com/api/oauth/usage');
  assert.deepEqual(seen.init, { headers: { Authorization: 'Bearer cla-token', 'anthropic-beta': 'oauth-2025-04-20' } });
  assert.equal(r.windows[0].label, '5 h');
  assert.equal(await fetchClaudeUsage(async () => ({ ok: false }), 'cla-token'), null);
});

test('fetchProviders asks every provider the store shows and skips failures', async () => {
  const urls = [];
  const fetchImpl = async (url, init) => {
    urls.push(url);
    if (url.includes('chatgpt.com')) throw Error('down');
    if (url.includes('nan.builders')) return { ok: true, json: async () => ({ credits: { allowance: 10, used: 4 } }) };
    return { ok: true, json: async () => ({ five_hour: { utilization: 12 } }) };
  };
  const out = await fetchProviders(fetchImpl, [
    { id: 'nan', key: 'sk' },
    { id: 'codex', access: 'oa', entry: { account_id: 'acc' } },
    { id: 'claude', access: 'cla', entry: {} },
  ]);
  assert.equal(urls.length, 3);
  assert.equal(out.nan.used, 4);
  assert.equal(out.codex, undefined, 'a failed provider stays out');
  assert.equal(out.claude.windows[0].pct, 12);
});

test('the url env overrides reach the session providers, the way NAN_USAGE_URL does', async () => {
  const seen = [];
  const fetchImpl = async (url) => { seen.push(url); return { ok: true, json: async () => ({}) }; };
  process.env.CODEX_USAGE_URL = 'http://127.0.0.1:9/codex';
  process.env.CLAUDE_USAGE_URL = 'http://127.0.0.1:9/claude';
  try {
    await fetchCodexUsage(fetchImpl, 't', null);
    await fetchClaudeUsage(fetchImpl, 't');
  } finally {
    delete process.env.CODEX_USAGE_URL;
    delete process.env.CLAUDE_USAGE_URL;
  }
  assert.deepEqual(seen, ['http://127.0.0.1:9/codex', 'http://127.0.0.1:9/claude']);
});

test('each provider panel names itself, its plan and the window resets', () => {
  const nan = creditsFromUsage({ credits: { allowance: 14000, used: 5640 } });
  assert.equal(readingTitle(nan), 'Credits');
  assert.equal(panelNum(nan), '5,640 / 14,000');
  const codex = codexFromUsage({ plan_type: 'plus', rate_limit: { primary_window: { used_percent: 62, resets_at: '2026-02-14T21:30:00Z' } } });
  assert.equal(readingTitle(codex), 'Codex · Plus');
  assert.equal(resetsText(codex.windows[0].resets) !== null, true);
  assert.equal(panelNum(codex), `resets ${resetsText(codex.windows[0].resets)}`);
  assert.equal(readingTitle(codexFromUsage({ plan_type: 'pro', rate_limit: { primary_window: { used_percent: 1 } } })), 'Codex · Pro');
  assert.equal(readingTitle(codexFromUsage({ rate_limit: { primary_window: { used_percent: 1 } } })), 'Codex');
  const claude = claudeFromUsage({ five_hour: { utilization: 37, resets_at: '2026-02-14T18:00:00Z' } });
  assert.equal(readingTitle(claude), 'Claude');
  assert.equal(panelNum(claude), `resets ${resetsText(claude.windows[0].resets)}`);
  assert.equal(panelNum(codexFromUsage({ rate_limit: { primary_window: { used_percent: 1 } } })), '');
});

test('resetsText renders the local wall clock, or nothing for a missing value', () => {
  assert.equal(resetsText(null), null);
  assert.equal(resetsText('not a date'), null);
  const t = resetsText(new Date(2026, 1, 14, 21, 30).toISOString());
  assert.match(t, /^\d{2}:\d{2}$/);
});

test('the tooltip names the plan, the windows and the reset', () => {
  const codex = codexFromUsage({ plan_type: 'plus', rate_limit: { primary_window: { used_percent: 62.4, resets_at: '2026-02-14T21:30:00Z' }, secondary_window: { used_percent: 18 } } });
  assert.match(readingTooltip(codex), /^Codex · Plus · 5 h 62% used · semana 18% used · resets \d{2}:\d{2}$/);
  const claude = claudeFromUsage({ five_hour: { utilization: 37 } });
  assert.match(readingTooltip(claude), /^Claude · 5 h 37% used$/);
  assert.equal(readingTooltip(null), '');
});

test('an equal reading is not a change, a different one is', () => {
  const a = creditsFromUsage({ credits: { allowance: 0, used: 0, remaining: 0, frozen: true } });
  assert.equal(a.frozen, true);
  assert.equal(sameCredits(a, { ...a, at: a.at + 1 }), true);
  assert.equal(sameCredits(a, { ...a, used: 1 }), false);
  assert.equal(sameCredits(null, a), false);
  const codex = codexFromUsage({ plan_type: 'plus', rate_limit: { primary_window: { used_percent: 62 } } });
  assert.equal(sameReading(codex, { ...codex, at: codex.at + 1 }), true);
  assert.equal(sameReading(codex, { ...codex, plan: 'pro' }), false);
  assert.equal(sameReading(codex, { ...codex, windows: [...codex.windows, { label: 'x', pct: 1, resets: null }] }), false);
  assert.equal(sameReading(codex, { ...codex, windows: [{ ...codex.windows[0], pct: 63 }] }), false);
  assert.equal(sameReading(codex, null), false);
});

test('the tab strip is every provider with a reading and the shared tab wins', () => {
  const readings = { nan: { kind: 'nan' }, claude: { kind: 'claude' } };
  assert.deepEqual(['nan', 'codex', 'claude'].filter((id) => Boolean(readings[id])), ['nan', 'claude']);
  assert.equal(activeId(readings, 'claude'), 'claude', 'the shared tab choice wins while it has a reading');
  assert.equal(activeId(readings, 'codex'), 'nan', 'a stale choice falls back to the first provider');
  assert.equal(activeId({}, 'nan'), null);
});

test('each provider links to its own usage page', () => {
  assert.equal(CREDITS_URL, 'https://cloud.nan.builders/dashboard');
  assert.equal(creditsUrl('nan'), 'https://cloud.nan.builders/dashboard');
  assert.equal(creditsUrl('codex'), 'https://chatgpt.com/codex/settings/usage');
  assert.equal(creditsUrl('claude'), 'https://claude.ai/settings/usage');
  assert.equal(creditsUrl('gone'), CREDITS_URL);
  assert.deepEqual(CREDITS_URLS, {
    nan: 'https://cloud.nan.builders/dashboard',
    codex: 'https://chatgpt.com/codex/settings/usage',
    claude: 'https://claude.ai/settings/usage',
  });
});

test('the credits block opens the NaN dashboard with each platform launcher', () => {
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
  const payload = JSON.stringify({ nan: { allowance: 14000, used: 3210, remaining: 10790, pack_credits: 0, frozen: false, period_end: '2026-12-20T00:00:00Z' } });
  const seen = [];
  const run = async (cmd, args, options) => { seen.push({ cmd, args, options }); return { code: 0, stdout: payload + '\n', stderr: '' }; };
  const found = await remoteCredits(run, ['vps', 'dev'], { machine: 'dev', python: 'python' });
  assert.equal(found.credits.used, 3210, 'credits keeps the NaN reading');
  assert.deepEqual(found.readings.nan, found.credits);
  assert.equal(found.machine, 'dev');
  assert.equal(found.python, 'python');
  assert.equal(seen.length, 1);
  assert.equal(seen[0].cmd, 'python');
  assert.deepEqual(seen[0].args, ['-c', REMOTE_PROBE]);
  assert.equal(seen[0].options.on, 'dev');
  assert.equal(seen[0].options.timeout, 20000);
});

test('remoteCredits normalises the multi-provider answer with the same functions', async () => {
  const payload = JSON.stringify({
    nan: { allowance: 14000, used: 3210 },
    codex: { plan_type: 'plus', rate_limit: { primary_window: { used_percent: 62 } } },
    claude: { five_hour: { utilization: 37 } },
  });
  const run = async () => ({ code: 0, stdout: payload, stderr: '' });
  const found = await remoteCredits(run, ['vps'], {});
  assert.deepEqual(Object.keys(found.readings), ['nan', 'codex', 'claude']);
  assert.equal(found.readings.codex.plan, 'plus');
  assert.equal(found.readings.claude.windows[0].label, '5 h');
});

test('remoteCredits moves past a machine with no key or unreachable, and gives up quietly', async () => {
  const payload = JSON.stringify({ nan: { allowance: 10, used: 4 } });
  const calls = [];
  const run = async (cmd, args, options) => {
    calls.push(`${options.on}:${cmd}`);
    if (options.on === 'dead') throw Error('unreachable');
    if (options.on === 'nokey') return { code: 1, stdout: '', stderr: 'nan-credits: no provider answered' };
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
test('the remote probe reads every provider on that machine and prints only the answers', { skip: python.status !== 0 && 'python3 not available' }, async () => {
  const { mkdtemp, mkdir, writeFile, rm } = await import('node:fs/promises');
  const { tmpdir } = await import('node:os');
  const { join } = await import('node:path');
  const { createServer } = await import('node:http');
  const dir = await mkdtemp(join(tmpdir(), 'nan-credits-'));
  const home = join(dir, 'home');
  const claim = { 'https://api.openai.com/auth': { chatgpt_account_id: 'acc-jwt' } };
  const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
  await mkdir(join(home, '.gentle-shell/agent'), { recursive: true });
  await writeFile(join(home, '.gentle-shell/agent/auth.json'), JSON.stringify({
    nan: { type: 'api_key', key: 'sk-test' },
    'openai-codex': { type: 'oauth', access: `h.${b64(claim)}.sig`, expires: Date.now() + 3600_000 },
    anthropic: { type: 'oauth', access: 'cla-token', expires: Date.now() + 3600_000 },
  }));
  const hits = [];
  const server = createServer((req, res) => {
    hits.push({ url: req.url, auth: req.headers.authorization, account: req.headers['chatgpt-account-id'], beta: req.headers['anthropic-beta'] });
    res.writeHead(200, { 'Content-Type': 'application/json' });
    if (req.url.includes('wham')) res.end(JSON.stringify({ plan_type: 'plus', rate_limit: { primary_window: { used_percent: 62 } } }));
    else if (req.url.includes('oauth/usage')) res.end(JSON.stringify({ five_hour: { utilization: 37 } }));
    else res.end(JSON.stringify({ credits: { allowance: 14000, used: 3210, remaining: 10790, frozen: false, period_end: '2026-12-20T00:00:00Z' } }));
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
    const ok = await run({ NAN_USAGE_URL: `http://127.0.0.1:${port}/v1/usage`, CODEX_USAGE_URL: `http://127.0.0.1:${port}/wham/usage`, CLAUDE_USAGE_URL: `http://127.0.0.1:${port}/api/oauth/usage` });
    assert.equal(ok.status, 0, ok.stderr);
    assert.equal(ok.stdout.includes('sk-test'), false, 'the probe must not print the key');
    assert.equal(ok.stdout.includes('cla-token'), false, 'the probe must not print the access token');
    const answers = JSON.parse(ok.stdout);
    assert.deepEqual(Object.keys(answers).sort(), ['claude', 'codex', 'nan']);
    assert.equal(answers.codex.plan_type, 'plus');
    assert.equal(answers.claude.five_hour.utilization, 37);
    const nan = creditsFromUsage({ credits: answers.nan });
    assert.equal(nan.used, 3210);
    const codex = codexFromUsage(answers.codex);
    assert.equal(codex.plan, 'plus');
    const claude = claudeFromUsage(answers.claude);
    assert.equal(claude.windows[0].label, '5 h');
    assert.equal(hits.length, 3);
    assert.equal(hits[0].auth, 'Bearer sk-test');
    const day = new Date().toISOString().slice(0, 10);
    assert.equal(hits[0].url, `/v1/usage?start_date=${day}&end_date=${day}`);
    const codexHit = hits.find((h) => h.url.includes('wham'));
    assert.equal(codexHit.auth, 'Bearer h.' + b64(claim) + '.sig');
    assert.equal(codexHit.account, 'acc-jwt', 'the account id comes from the JWT claim');
    const claudeHit = hits.find((h) => h.url.includes('oauth/usage'));
    assert.equal(claudeHit.auth, 'Bearer cla-token');
    assert.equal(claudeHit.beta, 'oauth-2025-04-20');
    const noKey = await new Promise((resolve) => {
      const child = spawn('python3', ['-c', REMOTE_PROBE], { env: { PATH: process.env.PATH, HOME: dir } });
      let stdout = '';
      child.stdout.on('data', (chunk) => { stdout += chunk; });
      child.on('close', (status) => resolve({ status, stdout }));
    });
    assert.equal(noKey.status, 1);
    assert.equal(noKey.stdout, '');
    const down = await run({ NAN_USAGE_URL: 'http://127.0.0.1:1/v1/usage', CODEX_USAGE_URL: 'http://127.0.0.1:1/wham', CLAUDE_USAGE_URL: 'http://127.0.0.1:1/claude' });
    assert.equal(down.status, 1);
    assert.equal(down.stdout, '');
  } finally {
    server.close();
    await rm(dir, { recursive: true, force: true });
  }
});
