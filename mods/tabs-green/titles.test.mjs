import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';

const source = (await readFile(new URL('./main.js', import.meta.url), 'utf8'))
  .replace(/^import \{([^}]+)\} from "(?:herdr|gpui-kit|gpui-base)";/gm, 'const {$1} = fake;')
  .replace('export default class', 'return class');
const { default: makeTabs } = await import(`data:text/javascript;base64,${Buffer.from(`export default (fake, localStorage) => {\n${source}\n}`).toString('base64')}`);

function labels(tabs, panes) {
  const roots = new Map(), tree = new WeakMap();
  const text = value => typeof value === 'string' ? [value] : (tree.get(value) ?? []).flatMap(text);
  const node = () => {
    const children = [];
    const builder = new Proxy({}, { get: (_, method) => (...args) => {
      if (method === 'id') roots.set(args[0], builder);
      if (method === 'child') children.push(args[0]);
      if (method === 'when' && args[0]) args[1](builder);
      return builder;
    } });
    tree.set(builder, children);
    return builder;
  };
  const Tabs = makeTabs({ View: class {}, div: node, image: node, svg: node, h_flex: node,
    ScrollHandle: { new: () => ({ scroll_to_item() {} }) }, spaces: () => [{ active: true, tabs }],
    panes: () => panes, theme: () => ({}), layout: () => ({}), shared: () => undefined, window: () => ({}),
  }, { getItem: () => null });
  const view = new Tabs(); view.init(); view.render();
  return tabs.map(({ id }) => text(roots.get(`tab-${id}`)));
}

test('unnamed numeric tabs use their live session title before falling back to the program or Terminal', () => {
  assert.deepEqual(labels([
    { id: 'a', name: '1', named: false }, { id: 'b', name: '2', named: false },
    { id: 'c', name: '3', named: false }, { id: 'd', name: '4', named: false },
  ], [
    { tab: 'a', title: 'π - Remote activity', program: { agent: true, name: 'gentle-shell' } },
    { tab: 'b', title: 'π - Project session', program: { agent: true, name: 'gentle-shell' } },
    { tab: 'c', title: ' ', program: { agent: true, name: 'gentle-shell' } },
  ]), [['π - Remote activity'], ['π - Project session'], ['gentle-shell'], ['Terminal']]);
});

test('explicit titles and older automatic identifiers keep their intended labels', () => {
  assert.deepEqual(labels([
    { id: 'a', name: '2', named: true }, { id: 'b', name: 'tb7' }, { id: 'c', name: 'Backend', named: true, zoomed: true },
  ], [{ tab: 'a', title: 'π - Another session', program: { name: 'Shell' } },
    { tab: 'b', program: { name: 'Shell' } }, { tab: 'c', title: 'π - Session title' }]), [['2'], ['Shell'], ['Backend Z']]);
});

test('automatic zoomed labels use the agent pane, while explicit tbN names stay literal', () => {
  assert.deepEqual(labels([
    { id: 'a', name: 'tb7', zoomed: true },
    { id: 'b', name: 'tb8', named: true },
  ], [
    { tab: 'a', title: 'Other split' },
    { tab: 'a', title: 'π - Agent session', program: { agent: true, name: 'Shell' } },
    { tab: 'b', title: 'Ignored live title' },
  ]), [['π - Agent session Z'], ['tb8']]);
});
