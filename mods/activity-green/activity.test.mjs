import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const model = await readFile(new URL('./model.js', import.meta.url), 'utf8');
const { focusedActivity } = await import(`data:text/javascript;base64,${Buffer.from(model).toString('base64')}`);
const address = 'debian/t1';
const reading = { pids: [10, 11], active: 1, items: [{ name: 'gentle-ai-explore', state: 'running', step: 'read' }],
  attention: null, todos: { done: 1, total: 3 }, jobs: { running: 2, recent: 1 } };
const records = { machine: 'debian', sessions: { [address]: reading } };
const terminals = [{ address, state: 'live', pid: 11, foreground: { pid: 10 } }];

test('Activity selects only the focused live terminal on the active remote machine', () => {
  assert.deepEqual(focusedActivity(records, 'debian', { terminal: address }, terminals), reading);
  assert.deepEqual(focusedActivity(records, 'debian', { terminal: 'debian/t2', shown: address }, terminals), reading);
  for (const [host, focus, list] of [
    ['another', { terminal: address }, terminals], ['debian', { terminal: 'debian/t2' }, terminals],
    ['debian', null, terminals], ['debian', { terminal: address }, [{ ...terminals[0], state: 'finished' }]],
    ['debian', { terminal: address }, [{ ...terminals[0], foreground: { pid: 12 } }]],
  ]) assert.equal(focusedActivity(records, host, focus, list), null);
});

test('Activity hides the starting placeholder but shows a reported tool for a running subagent', async () => {
  const moduleUrl = source => `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`;
  const source = (await readFile(new URL('./main.js', import.meta.url), 'utf8'))
    .replace('./model.js', moduleUrl(model))
    .replace(/^import \{([^}]+)\} from "(?:herdr|gpui-kit|gpui-base)";/gm, 'const {$1} = fake;')
    .replace('export default class', 'return class');
  const imports = source.split('\n').find(line => line.startsWith('import '));
  const { default: makeActivity } = await import(moduleUrl(`${imports}\nexport default fake => {\n${source.replace(imports, '')}\n}`));
  const render = (step) => {
    const text = [];
    const node = () => new Proxy({}, { get: (_, method) => (...args) => {
      if (method === 'child' && typeof args[0] === 'string') text.push(args[0]);
      if (method === 'when' && args[0]) args[1](node());
      return node();
    } });
    const Activity = makeActivity({ View: class {}, div: node, v_flex: node, h_flex: node, theme: () => ({}),
      focused: () => ({ terminal: address }), spaces: () => [{ active: true, machine: 'debian' }], terminals: () => terminals,
      shared: () => ({ ...records, sessions: { [address]: { ...reading, items: [{ ...reading.items[0], step }] } } }),
    });
    new Activity().render();
    return text;
  };
  assert.ok(render('starting').includes('running'));
  assert.ok(!render('starting').includes('starting'));
  assert.ok(render('grep').includes('grep'));
});

test('my-green keeps the existing side panels and adds Activity as an opt-in tab', async () => {
  const layout = JSON.parse(await readFile(new URL('../../layouts/my-green.json', import.meta.url), 'utf8'));
  const find = (node, id) => node.id === id ? node : node.children?.map(child => find(child, id)).find(Boolean);
  assert.equal(find(layout, 'panel-body').active, 'files');
  assert.deepEqual(find(layout, 'panel-body').children.map(node => [node.id, node.content.mod]), [
    ['files', 'better-files'], ['changes', 'better-changes'], ['issues', 'issues'], ['activity', 'activity-green'],
  ]);
  const tabs = await readFile(new URL('../tabs-green/main.js', import.meta.url), 'utf8');
  assert.match(tabs, /panelButton\("activity", "Activity",/);
});
