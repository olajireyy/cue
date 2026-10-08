import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';
import ts from 'typescript';

const source = readFileSync(new URL('./nativeUpdatePolicy.ts', import.meta.url), 'utf8');
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS } }).outputText;
const exports = {};
vm.runInNewContext(compiled, { exports, Number, String });
const { androidUpdate, windowsUpdate } = exports;

test('the newest Android build has no notice and an older build gets an optional update by default', () => {
  const links = { android: 'https://files.example/Cue.apk', android_version_code: 16,
    android_min_supported_version_code: 0 };
  assert.equal(androidUpdate(16, links), null);
  assert.equal(androidUpdate(15, links).required, false);
});

test('Android update becomes required only below a valid minimum', () => {
  const links = { android: 'https://files.example/Cue.apk', android_version_code: 17,
    android_min_supported_version_code: 16 };
  assert.equal(androidUpdate(15, links).required, true);
  assert.equal(androidUpdate(16, links).required, false);
  assert.equal(androidUpdate(15, { ...links, android_min_supported_version_code: 18 }).required, false);
});

test('Windows versions use semantic comparison and the minimum independently of the latest', () => {
  const links = { windows: 'https://files.example/Cue.exe', windows_version: '0.3.0',
    windows_min_supported_version: '0.2.0' };
  assert.equal(windowsUpdate('0.1.0', links).required, true);
  assert.equal(windowsUpdate('0.2.0', links).required, false);
  assert.equal(windowsUpdate('0.3.0', links), null);
});
