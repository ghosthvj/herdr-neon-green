import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
const load = async file => import(`data:text/javascript;base64,${(await readFile(new URL(file, import.meta.url))).toString('base64')}`);
const { refreshActivity, publishActivity, ACTIVITY_KEY } = await load('./activity-probe.js');

const target = { on: 'debian', cards: [['debian/t1', [10, 11]]] };
const context = { attention: 'question', todos: { done: 1, total: 3 }, jobs: { running: 2, recent: 1 } };
const session = { terminal: 0, active: 1, items: [{ name: 'custom-name', state: 'running', step: 'read' }], context };

test('publication is scoped, minimized, and emitted only on change', async () => {
  const state = {};
  const remote = (reply) => async () => ({ code: 0, stdout: JSON.stringify(reply) });
  let saved = null;
  const writes = [];
  const write = (key, value) => { writes.push([key, value]); saved = value; };
  await refreshActivity(state, () => target, remote([session]));
  publishActivity(state, target, () => saved, write);
  publishActivity(state, target, () => saved, write);
  assert.deepEqual(writes, [[ACTIVITY_KEY, { machine: 'debian', sessions: {
    'debian/t1': { pids: [10, 11], active: 1, items: [{ name: 'Subagent', state: 'running', step: 'read' }], ...context },
  } }]]);
  publishActivity(state, { ...target, on: 'other' }, () => saved, write);
  assert.deepEqual(writes.at(-1), [ACTIVITY_KEY, null]);
  assert.equal(writes.length, 2);
});

test('the remote reply rejects unknown context keys, content strings and invalid counts', async () => {
  for (const invalid of [{ ...context, question: 'not projected' }, { ...context, attention: 'raw text' },
    { ...context, todos: { done: 4, total: 3 } }, { ...context, jobs: { running: -1, recent: 0 } }]) {
    const state = {};
    await refreshActivity(state, () => target, async () => ({ code: 0, stdout: JSON.stringify([{ ...session, context: invalid }]) }));
    assert.equal(state.result, undefined);
    assert.equal(state.message, 'Bad reply');
  }
});
