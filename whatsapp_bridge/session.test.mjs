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

test('unchanged saves and restored sessions do not write again', async () => {
  const snapshots = [];
  const auth = createAuth(null, async value => snapshots.push(value));
  await Promise.all([auth.save(), auth.save(), auth.save()]);
  assert.equal(snapshots.length, 1);
  const restored = createAuth(snapshots[0], async value => snapshots.push(value));
  await restored.save();
  assert.equal(snapshots.length, 1);
  await restored.state.keys.set({ session: { contact: Buffer.from([1, 2, 3]) } });
  await restored.state.keys.set({ session: { contact: Buffer.from([1, 2, 3]) } });
  assert.equal(snapshots.length, 2);
});

test('changes during an in-flight save wait for their own durable snapshot', async () => {
  let release;
  let entered;
  const started = new Promise(resolve => { entered = resolve; });
  const snapshots = [];
  const auth = createAuth(null, async value => {
    snapshots.push(value);
    if (snapshots.length === 1) { entered(); await new Promise(resolve => { release = resolve; }); }
  });
  const first = auth.save();
  await started;
  let finished = false;
  const second = auth.state.keys.set({ session: { contact: Buffer.from([42]) } }).then(() => { finished = true; });
  await Promise.resolve();
  assert.equal(finished, false);
  release();
  await Promise.all([first, second]);
  assert.equal(snapshots.length, 2);
  const restored = createAuth(snapshots[1], async () => {});
  assert.deepEqual((await restored.state.keys.get('session', ['contact'])).contact, Buffer.from([42]));
});

const message = {
  key: { remoteJid: 'group@g.us', participant: '2348012345678@s.whatsapp.net', id: 'test-message', fromMe: false },
  pushName: 'Ada', messageTimestamp: 1790553600,
  message: { conversation: 'Team meeting tomorrow at 10am' },
};
test('incoming text retains actual message ID, sender, group, timestamp and full body', () => {
  assert.deepEqual(incomingMessage(message, 'Team'), {
    text: message.message.conversation, sender: 'Ada (+2348012345678)', group: 'Team',
    id: 'group@g.us:test-message', timestamp: 1790553600,
  });
});
test('saved linked-account contact name beats profile name and survives session restore', async () => {
  let snapshot;
  const initial = createAuth(null, async value => { snapshot = value; });
  await initial.rememberContacts([{ id: '2348012345678@s.whatsapp.net', name: 'My Interviewer', notify: '~' }]);
  assert.equal(incomingMessage(message, 'Team', initial.contactNames).sender, 'My Interviewer');
  const restored = createAuth(snapshot, async () => {});
  assert.equal(incomingMessage(message, 'Team', restored.contactNames).sender, 'My Interviewer');
  assert.equal(incomingMessage({ ...message, pushName: '~' }, 'Team').sender, '+2348012345678');
  assert.equal(incomingMessage({ ...message, pushName: '~ Ada' }, 'Team').sender, 'Ada (+2348012345678)');
});
test('a saved contact name follows WhatsApp phone and linked IDs in either event order', async () => {
  let snapshot;
  const auth = createAuth(null, async value => { snapshot = value; });
  const lid = '12345@lid', pn = '2348012345678@s.whatsapp.net';
  await auth.rememberContacts([{ id: pn, name: 'My Interviewer' }]);
  await auth.rememberContacts([], [{ lid, pn }]);
  const linkedMessage = { ...message, key: { ...message.key, participant: lid, participantAlt: undefined } };
  assert.equal(incomingMessage(linkedMessage, 'Team', auth.contactNames).sender, 'My Interviewer');
  const restored = createAuth(snapshot, async () => {});
  await restored.rememberContacts([{ id: lid, name: 'Updated Interviewer' }]);
  assert.equal(incomingMessage(message, 'Team', restored.contactNames).sender, 'Updated Interviewer');
  assert.equal(incomingMessage(linkedMessage, 'Team', restored.contactNames).sender, 'Updated Interviewer');
  assert.equal(incomingMessage(linkedMessage, 'Team', {}, restored.contactLinks).sender, 'Ada (+2348012345678)');
  assert.equal(incomingMessage(linkedMessage, 'Team').sender, 'Ada');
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
test('edited messages unwrap protocolMessage or editedMessage and target original message ID', () => {
  const editedProtocolMessage = {
    key: { remoteJid: 'group@g.us', participant: '2348012345678@s.whatsapp.net', id: 'new-edit-msg-id', fromMe: false },
    pushName: 'Ada', messageTimestamp: 1790553605,
    message: {
      protocolMessage: {
        type: 14,
        key: { id: 'original-target-id' },
        editedMessage: { conversation: 'Team meeting rescheduled to 3pm' },
      },
    },
  };
  const result = incomingMessage(editedProtocolMessage, 'Team');
  assert.equal(result.text, 'Team meeting rescheduled to 3pm');
  assert.equal(result.id, 'group@g.us:original-target-id');
  assert.equal(result.is_edit, true);
});


test('one changed key sends a small delta instead of the complete session', async () => {
  let snapshot;
  const initial = createAuth(null, async value => { snapshot = value; });
  initial.state.creds.registered = true;
  const keys = Object.fromEntries(Array.from({ length: 1000 }, (_, i) => [`contact-${i}`, Buffer.alloc(128, i % 256)]));
  await initial.state.keys.set({ session: keys });
  const updates = [];
  const auth = createAuth(snapshot, async () => assert.fail('must not rewrite snapshot'), async value => updates.push(value));
  await auth.state.keys.set({ session: { 'contact-500': Buffer.from([5, 6, 7]) } });
  assert.equal(updates.length, 1);
  assert.deepEqual(Object.keys(updates[0].keys.session), ['contact-500']);
  assert.equal(updates[0].creds, undefined);
  assert.ok(JSON.stringify(updates[0]).length < snapshot.length / 100);
  const reconstructed = JSON.parse(snapshot);
  Object.assign(reconstructed.keys.session, updates[0].keys.session);
  const restored = createAuth(JSON.stringify(reconstructed), async () => assert.fail('unexpected write'));
  assert.deepEqual((await restored.state.keys.get('session', ['contact-500']))['contact-500'], Buffer.from([5, 6, 7]));
  await auth.state.keys.set({ session: { 'contact-500': null } });
  assert.equal(updates[1].keys.session['contact-500'], null);
  await auth.save();
  assert.equal(updates.length, 2);
});

test('failed delta is retried, and changes during a write remain durable', async () => {
  let snapshot;
  const initial = createAuth(null, async value => { snapshot = value; });
  initial.state.creds.registered = true;
  await initial.save();
  let attempts = 0, release, entered;
  const started = new Promise(resolve => { entered = resolve; });
  const updates = [];
  const auth = createAuth(snapshot, async () => assert.fail('full write'), async value => {
    if (++attempts === 1) throw new Error('offline');
    updates.push(value);
    if (attempts === 2) { entered(); await new Promise(resolve => { release = resolve; }); }
  });
  await assert.rejects(auth.state.keys.set({ session: { first: 'one' } }), /offline/);
  const retry = auth.save();
  await started;
  let finished = false;
  const next = auth.state.keys.set({ session: { second: 'two' } }).then(() => { finished = true; });
  await Promise.resolve();
  assert.equal(finished, false);
  release();
  await Promise.all([retry, next]);
  assert.equal(updates[0].keys.session.first, 'one');
  assert.deepEqual(updates[1].keys.session, { second: 'two' });
});

test('registration saves a full baseline before credential-only deltas', async () => {
  const snapshots = [], updates = [];
  const auth = createAuth(null, async value => snapshots.push(value), async value => updates.push(value));
  await auth.save(); // Server intentionally ignores unregistered state.
  auth.state.creds.registered = true;
  await auth.save();
  assert.equal(snapshots.length, 2);
  assert.equal(updates.length, 0);
  auth.state.creds.testCounter = 1;
  await auth.save();
  assert.equal(updates.length, 1);
  assert.equal(updates[0].creds.testCounter, 1);
  assert.deepEqual(updates[0].keys, {});
});
