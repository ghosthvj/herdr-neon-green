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
      else if (method === 'child') target.contents.push(args[0]);
      else if (method === 'children') target.contents.push(...args[0]);
      return builder;
    };
  } });
  return builder;
};
const strings = item => typeof item === 'string' ? [item] : item?.contents?.flatMap(strings) ?? [];
const find = (item, id) => item?.key === id ? item : item?.contents?.map(child => find(child, id)).find(Boolean);

async function zones(status, counts) {
  const address = 'debian/t1';
  const agent = { address, status, tab: 'tab1', pane: 'pane1', space_name: 'project', program: { name: 'gentle-shell' } };
  const terminal = { ...agent, state: 'live', pid: 10 };
  let count = 0, tick, pending;
  const fake = {
    View: class {}, div: node, image: node, svg: node, v_flex: node, h_flex: node,
    agents: () => [agent], terminals: () => [terminal], panes: () => [], focused: () => null,
    spaces: () => [{ active: true, machine: 'debian', tabs: [] }],
    exec: async () => ({ code: 0, stdout: JSON.stringify([{ terminal: 0, active: count, items: [] }]) }),
    run() {}, theme: () => ({ working: '#123456', idle: '#555555', blocked: '#ff8800' }),
    shared: () => 'zones', setShared() {}, setAgentOrder() {}, openOverlay() {}, closeOverlay() {},
    props: () => ({}), window() {}, layout: () => ({ id: 'sidebar', size: { px: 268 } }),
  };
  const View = makeView(fake, { getItem: () => null, removeItem() {}, setItem() {} });
  const cx = { timer: { every(ms, cb) { if (ms === 2000) tick = () => cb(cx); } }, spawn(cb) { pending = cb(cx); }, notify() {} };
  const view = new View();
  view.init({}, cx);
  const frames = [];
  for (count of counts) {
    tick();
    await pending;
    const frame = view.render(cx);
    frames.push({ all: strings(frame), card: strings(find(frame, `zone-${address}`)) });
  }
  return frames;
}

test('an idle parent with active subagents moves to NOW until they finish', async () => {
  const [one, two, finished] = await zones('idle', [1, 2, 0]);
  assert.ok(one.all.includes('NOW'));
  assert.ok(!one.all.includes('IDLE'));
  assert.ok(one.card.includes('Waiting on 1 subagent'));
  assert.ok(two.card.includes('Waiting on 2 subagents'));
  assert.ok(finished.all.includes('IDLE'));
  assert.ok(!finished.all.includes('NOW'));
  assert.ok(!finished.card.some(text => text.startsWith('Waiting on')));
});

test('native working and blocked states retain precedence over background subagents', async () => {
  for (const [status, zone] of [['working', 'NOW'], ['blocked', 'NEEDS YOU']]) {
    const [frame] = await zones(status, [1]);
    assert.ok(frame.all.includes(zone));
    assert.ok(frame.card.includes('Active: 1'));
    assert.ok(!frame.card.some(text => text.startsWith('Waiting on')));
  }
});
