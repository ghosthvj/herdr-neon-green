// node --test mods/tabs-green/layout.test.mjs : the side panel is Files, Changes and GitHub, and the
// tab bar offers exactly one button per panel that the layout owns.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';

const layout = JSON.parse(await readFile(new URL('../../layouts/my-green.json', import.meta.url), 'utf8'));
const tabs = await readFile(new URL('./main.js', import.meta.url), 'utf8');
const find = (node, id) => node.id === id ? node : node.children?.map(child => find(child, id)).find(Boolean);

test('my-green keeps three side panels: Files, Changes and GitHub', () => {
  const body = find(layout, 'panel-body');
  assert.equal(body.active, 'files');
  assert.deepEqual(body.children.map(node => [node.id, node.content.mod]), [
    ['files', 'better-files'], ['changes', 'better-changes'], ['github', 'github'],
  ]);
});

test('the tab bar offers a button for GitHub and none for the retired panels', () => {
  assert.match(tabs, /panelButton\("github", "GitHub", "mods\/github\/icons\/github\.svg"\)/);
  assert.doesNotMatch(tabs, /panelButton\("issues"/);
  assert.doesNotMatch(tabs, /panelButton\("activity"/);
  // A layout-owned panel only shows a button if the tab bar learns about it.
  assert.match(tabs, /for \(const id of \["github"\]\)/);
});

test('the retired mods are gone', () => {
  assert.equal(existsSync(new URL('../issues/', import.meta.url)), false, 'mods/issues is deleted');
  assert.equal(existsSync(new URL('../activity-green/', import.meta.url)), false, 'mods/activity-green is deleted');
  assert.equal(existsSync(new URL('./issues.svg', import.meta.url)), false, 'the Issues icon is deleted');
});
