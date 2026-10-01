import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

test('routine polling pauses while hidden/offline, resumes, and cleans up', () => {
  const document = new EventTarget();
  document.hidden = false;
  const window = new EventTarget();
  let tick;
  let cleared = false;
  window.setInterval = (callback, delay) => {
    assert.equal(delay, 30000);
    tick = callback;
    return 7;
  };
  window.clearInterval = (id) => { assert.equal(id, 7); cleared = true; };
  const navigator = { onLine: true };
  const exports = {};
  const source = readFileSync(new URL('./polling.ts', import.meta.url), 'utf8');
  vm.runInNewContext(ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS },
  }).outputText, { exports, window, document, navigator });
  let calls = 0;
  const stop = exports.pollWhileVisible(() => { calls++; }, 30000);
  tick();
  assert.equal(calls, 1);
  document.hidden = true;
  tick();
  document.dispatchEvent(new Event('visibilitychange'));
  assert.equal(calls, 1);
  document.hidden = false;
  document.dispatchEvent(new Event('visibilitychange'));
  assert.equal(calls, 2);
  navigator.onLine = false;
  tick();
  assert.equal(calls, 2);
  navigator.onLine = true;
  window.dispatchEvent(new Event('online'));
  assert.equal(calls, 3);
  stop();
  assert.equal(cleared, true);
  window.dispatchEvent(new Event('online'));
  document.dispatchEvent(new Event('visibilitychange'));
  assert.equal(calls, 3);
});
