import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const moduleUrl = source => `data:text/javascript;base64,${Buffer.from(source).toString('base64')}`;
const probe = moduleUrl(await readFile(new URL('./activity-probe.js', import.meta.url), 'utf8'));
const source = (await readFile(new URL('./main.js', import.meta.url), 'utf8'))
  .replace('./activity-probe.js', probe)
  .replace(/^import \{([^}]+)\} from "(?:herdr|gpui-kit|gpui-base)";/gm, 'const {$1} = fake;')
  .replace('export default class', 'return class');
const imports = source.split('\n').find(line => line.startsWith('import '));
const { default: makeView } = await import(moduleUrl(`${imports}\nexport default (fake, localStorage) => {\n${source.replace(imports, '')}\n}`));

const node = () => {
  const tree = { contents: [] };
  const builder = new Proxy(tree, { get: (target, method) => {
    if (method in target) return target[method];
    return (...args) => {
      if (method === 'when' && args[0]) args[1](builder);
      else if (method === 'id') target.key = args[0];
      else if (method === 'on_click') target.click = args[0];
      else if (method === 'child') target.contents.push(args[0]);
      else if (method === 'children') target.contents.push(...args[0]);
      return builder;
    };
  } });
  return builder;
};
const strings = item => typeof item === 'string' ? [item] : item?.contents?.flatMap(strings) ?? [];
const find = (item, id) => item?.key === id ? item : item?.contents?.map(child => find(child, id)).find(Boolean);

function setup(status, execute) {
  const address = 'debian/t1';
  const agent = { address, status, tab: 'tab1', pane: 'pane1', space_name: 'project', program: { name: 'gentle-shell' } };
  const terminal = { ...agent, state: 'live', pid: 10 };
  let tick, pending, sort = "zones", activityVisible = false;
  const values = new Map(), commands = [];
  const fake = {
    View: class {}, div: node, image: node, svg: node, v_flex: node, h_flex: node,
    agents: () => [agent], terminals: () => [terminal], panes: () => [{ terminal: address, tab: agent.tab, branch: 'feat/compact-cards' }], focused: () => null,
    spaces: () => [{ active: true, machine: 'debian', tabs: [] }],
    exec: execute,
    run: (...args) => commands.push(args), theme: () => ({ working: '#123456', idle: '#555555', blocked: '#ff8800' }),
    shared: key => key === 'agents.sort' ? sort : values.get(key),
    setShared: (key, value) => values.set(key, value), setAgentOrder() {}, openOverlay() {}, closeOverlay() {},
    props: () => ({}), window() {}, layout: () => ({ id: 'root', children: [
      { id: 'sidebar', size: { px: 268 } },
      { id: 'panel', hidden: !activityVisible, children: [{ id: 'panel-body', active: 'activity' }] },
    ] }),
  };
  const View = makeView(fake, { getItem: () => null, removeItem() {}, setItem() {} });
  const cx = { timer: { every(ms, cb) { if (ms === 2000) tick = () => cb(cx); } }, spawn(cb) { pending = cb(cx); }, notify() {} };
  const view = new View();
  view.init({}, cx);
  return { tick: () => { tick(); return pending; }, render: () => view.render(cx), address, commands,
    setSort: value => { sort = value; }, showActivity: value => { activityVisible = value; },
    publication: () => values.get('neon.activity.v1') };
}

const reply = (active, attention = null, items = []) => ({ code: 0, stdout: JSON.stringify([{
  terminal: 0, active, items, context: { attention, todos: { done: 0, total: 0 }, jobs: { running: 0, recent: 0 } },
}]) });

async function zones(status, counts) {
  let count = 0;
  const view = setup(status, async () => reply(count));
  const frames = [];
  for (count of counts) {
    await view.tick();
    const frame = view.render();
    frames.push({ all: strings(frame), card: strings(find(frame, `zone-${view.address}`)) });
  }
  return frames;
}

test('Zones shows only the session state, not a branch or total active count', async () => {
  const [one, two, finished] = await zones('idle', [1, 2, 0]);
  assert.ok(one.all.includes('NOW'));
  assert.ok(!one.all.includes('IDLE'));
  assert.ok(one.card.includes('Waiting'));
  assert.ok(two.card.includes('Waiting'));
  for (const { card } of [one, two, finished]) {
    assert.ok(!card.includes('feat/compact-cards'));
    assert.ok(!card.some(text => /^(Active:|Waiting on)/.test(text)));
  }
  assert.ok(finished.all.includes('IDLE'));
  assert.ok(!finished.all.includes('NOW'));
  assert.ok(finished.card.includes('Idle'));
  assert.ok(!finished.card.includes('Waiting'));
});

test('Zones previews two subagents and expands the rest without focusing the terminal', async () => {
  let items = [
    { name: 'explorer', state: 'running', step: 'read' }, { name: 'worker', state: 'running', step: 'running' },
    { name: 'reviewer', state: 'queued', step: '' }, { name: 'researcher', state: 'running', step: 'grep' },
  ];
  const view = setup('idle', async () => reply(items.length, null, items));
  await view.tick();
  const card = () => find(view.render(), `zone-${view.address}`);
  const toggle = () => find(card(), `zone-subagents-toggle-${view.address}`);
  const click = () => {
    let stopped = false;
    toggle().click(null, { stop_propagation() { stopped = true; }, notify() {} });
    assert.equal(stopped, true);
    assert.deepEqual(view.commands, []);
  };
  assert.ok(strings(card()).includes('Waiting'));
  assert.ok(strings(card()).includes('explorer'));
  assert.ok(strings(card()).includes('worker'));
  assert.ok(!strings(card()).includes('reviewer'));
  assert.ok(!strings(card()).includes('researcher'));
  assert.ok(strings(card()).includes('· read'));
  assert.ok(!strings(card()).includes('· running'));
  assert.ok(strings(toggle()).includes('+2 subagents'));
  click();
  assert.ok(strings(card()).includes('reviewer'));
  assert.ok(strings(card()).includes('researcher'));
  assert.ok(strings(toggle()).includes('Show fewer'));
  click();
  assert.ok(!strings(card()).includes('reviewer'));
  items = items.slice(0, 2);
  await view.tick();
  assert.equal(toggle(), undefined);
  card().click();
  assert.deepEqual(view.commands, [['pane.focus', { pane: 'pane1' }]]);
});

test('Zones hides the starting placeholder for a running subagent but shows a reported tool', async () => {
  let step = 'starting';
  const view = setup('working', async () => reply(1, null, [{ name: 'explorer', state: 'running', step }]));
  const cardText = () => strings(find(view.render(), `zone-${view.address}`));
  await view.tick();
  assert.ok(cardText().includes('running'));
  assert.ok(!cardText().includes('· starting'));
  step = 'grep';
  await view.tick();
  assert.ok(cardText().includes('running'));
  assert.ok(cardText().includes('· grep'));
});

test('Zones does not offer expansion for subagents missing from the feed', async () => {
  const items = [{ name: 'explorer', state: 'running', step: 'read' }];
  const view = setup('working', async () => reply(4, null, items));
  await view.tick();
  const card = find(view.render(), `zone-${view.address}`);
  assert.ok(strings(card).includes('Working'));
  assert.ok(strings(card).includes('explorer'));
  assert.ok(!strings(card).some(text => /^(Active:|\+3 more)/.test(text)));
  assert.equal(find(card, `zone-subagents-toggle-${view.address}`), undefined);
});

test('native working and blocked states retain precedence over background subagents', async () => {
  for (const [status, zone, label] of [['working', 'NOW', 'Working'], ['blocked', 'NEEDS YOU', 'Needs you']]) {
    const [frame] = await zones(status, [1]);
    assert.ok(frame.all.includes(zone));
    assert.ok(frame.card.includes(label));
    assert.ok(!frame.card.includes('Waiting'));
    assert.ok(!frame.card.some(text => text.startsWith('Active:')));
  }
});


test('leaving Zones clears the shared value before the outstanding poll returns', async () => {
  let settle, calls = 0;
  const view = setup('idle', () => ++calls === 1 ? Promise.resolve(reply(1)) : new Promise(resolve => { settle = resolve; }));
  await view.tick();
  assert.equal(view.publication()?.sessions[view.address]?.active, 1);
  const pending = view.tick();
  view.setSort('grouped');
  view.render();
  assert.equal(view.publication(), null);
  view.setSort('zones');
  view.render();
  assert.equal(view.publication(), null);
  settle(reply(2));
  await pending;
  assert.equal(view.publication(), null);
});


test('the same reader supplies Activity outside Zones only while the panel is open', async () => {
  let calls = 0;
  const view = setup('idle', async () => { calls++; return reply(1); });
  view.setSort('grouped');
  await view.tick();
  assert.equal(calls, 0);
  view.showActivity(true);
  await view.tick();
  assert.equal(calls, 1);
  assert.equal(view.publication()?.sessions[view.address].active, 1);
  view.showActivity(false);
  view.render();
  await view.tick();
  assert.equal(calls, 1);
  assert.equal(view.publication(), null);
});


test('known attention moves the existing card to NEEDS YOU and clears when answered', async () => {
  let attention = 'question';
  const view = setup('idle', async () => reply(1, attention));
  for (const [kind, label] of [['question', 'Question pending'], ['approval', 'Approval pending']]) {
    attention = kind;
    await view.tick();
    const frame = view.render();
    assert.ok(strings(frame).includes('NEEDS YOU'));
    assert.ok(!strings(frame).includes('NOW'));
    const list = find(frame, 'ag-list');
    assert.equal(list.contents.filter(child => child.key === `zone-${view.address}`).length, 1);
    assert.ok(strings(find(list, `zone-${view.address}`)).includes(label));
  }
  attention = null;
  await view.tick();
  const frame = strings(view.render());
  assert.ok(frame.includes('NOW'));
  assert.ok(frame.includes('Waiting'));
  assert.ok(!frame.includes('NEEDS YOU'));
});
