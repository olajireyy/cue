import test from 'node:test';
import assert from 'node:assert/strict';
import { persistenceError, initializationMessage } from './persistence.mjs';

test('unreadable saved keys fail promptly and offer recovery', () => {
  const error = persistenceError(503, { code: 'session_unreadable' });
  assert.equal(error.permanent, true);
  assert.match(initializationMessage(error, 'restore'), /Forget saved connection/);
  assert.match(initializationMessage(error, 'restore'), /CUE_CREDENTIAL_KEY/);
});

test('database failure remains retryable and does not suggest deleting keys', () => {
  const error = persistenceError(503, null);
  assert.equal(error.permanent, false);
  assert.match(initializationMessage(error, 'restore'), /database/);
  assert.doesNotMatch(initializationMessage(error, 'restore'), /Forget/);
});

test('startup errors do not expose arbitrary error bodies or credentials', () => {
  const error = persistenceError(500, { code: 'private-token', error: 'private-token' });
  assert.doesNotMatch(error.message + initializationMessage(error, 'socket'), /private-token/);
  assert.equal(persistenceError(401, {}).permanent, true);
  assert.match(initializationMessage(new Error('private-token'), 'socket'), /Node dependencies/);
});
