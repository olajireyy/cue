import test from 'node:test';
import assert from 'node:assert/strict';
import { createAuth, incomingMessage } from './session.mjs';

test('auth preserves binary keys and deletions across encrypted-store round trips', async () => {
  let saved;
  const auth = createAuth(null, async value => { saved = value; });
  auth.state.creds.registered = true;
  await auth.state.keys.set({ session: { contact: Buffer.from([1, 2, 255]) } });
  const restored = createAuth(saved, async value => { saved = value; });
  assert.equal(restored.state.creds.registered, true);
  assert.deepEqual((await restored.state.keys.get('session', ['contact'])).contact, Buffer.from([1, 2, 255]));
  await restored.state.keys.set({ session: { contact: null } });
  assert.equal((await createAuth(saved, async () => {}).state.keys.get('session', ['contact'])).contact, undefined);
});

test('failed auth writes propagate, and subsequent saves can recover', async () => {
  let attempt = 0;
  const auth = createAuth(null, async () => { if (++attempt === 1) throw new Error('database offline'); });
  await assert.rejects(auth.save(), /database offline/);
  await auth.save();
  assert.equal(attempt, 2);
});

const message = {
  key: { remoteJid: 'group@g.us', participant: '2348012345678@s.whatsapp.net', id: 'test-message', fromMe: false },
  pushName: 'Ada', messageTimestamp: 1790553600,
  message: { conversation: 'Team meeting tomorrow at 10am' },
};
test('incoming text retains actual message ID, sender, group, timestamp and full body', () => {
  assert.deepEqual(incomingMessage(message, 'Team'), {
    text: message.message.conversation, sender: 'Ada', group: 'Team',
    id: 'group@g.us:test-message', timestamp: 1790553600,
  });
});
test('outgoing, broadcast, newsletter and non-text messages are ignored', () => {
  assert.equal(incomingMessage({ ...message, key: { ...message.key, fromMe: true } }), null);
  for (const remoteJid of ['status@broadcast', 'test@newsletter']) {
    assert.equal(incomingMessage({ ...message, key: { ...message.key, remoteJid } }), null);
  }
  assert.equal(incomingMessage({ ...message, message: { reactionMessage: { text: 'ok' } } }), null);
});
test('ephemeral message content and captions are extracted without downloading media', () => {
  assert.equal(incomingMessage({ ...message, message: { ephemeralMessage: { message: { extendedTextMessage: { text: 'Class at 4pm' } } } } }).text, 'Class at 4pm');
  assert.equal(incomingMessage({ ...message, message: { imageMessage: { caption: 'Lecture at 2pm' } } }).text, 'Lecture at 2pm');
});
