import { BufferJSON, initAuthCreds, proto, normalizeMessageContent } from '@whiskeysockets/baileys';
import { createHash } from 'node:crypto';

// Persist keys in Cue's encrypted PostgreSQL row, never in Render's temporary
// filesystem. Signal key writes must finish before their caller continues.
export function createAuth(serialized, persist) {
  const saved = serialized ? JSON.parse(serialized, BufferJSON.reviver) : {};
  const creds = saved.creds || initAuthCreds();
  const records = saved.keys || {};
  let pending = Promise.resolve();
  const encode = () => JSON.stringify({ creds, keys: records }, BufferJSON.replacer);
  const digest = value => createHash('sha256').update(value).digest('hex');
  let persistedHash = serialized ? digest(encode()) : null;
  function save() {
    const write = pending.then(async () => {
      // Read the latest state when this queued save runs. Overlapping updates
      // can share a durable snapshot, and unchanged events need no DB write.
      const snapshot = encode();
      const hash = digest(snapshot);
      if (hash === persistedHash) return;
      await persist(snapshot);
      // Failed saves must remain retryable; acknowledge only durable state.
      persistedHash = hash;
    });
    pending = write.catch(() => {});
    return write;
  }
  return {
    save,
    state: {
      creds,
      keys: {
        async get(type, ids) {
          return Object.fromEntries(ids.map(id => {
            let value = records[type]?.[id];
            if (type === 'app-state-sync-key' && value) value = proto.Message.AppStateSyncKeyData.fromObject(value);
            return [id, value];
          }));
        },
        async set(update) {
          for (const [type, values] of Object.entries(update)) {
            records[type] ||= {};
            for (const [id, value] of Object.entries(values)) {
              if (value == null) delete records[type][id];
              else records[type][id] = value;
            }
          }
          await save();
        },
      },
    },
  };
}

export function incomingMessage(message, groupName = '') {
  const jid = message.key?.remoteJid || '';
  if (message.key?.fromMe || !message.key?.id || !jid || jid.endsWith('@broadcast') || jid.endsWith('@newsletter')) return null;
  const content = normalizeMessageContent(message.message);
  const text = content?.conversation || content?.extendedTextMessage?.text ||
    content?.imageMessage?.caption || content?.videoMessage?.caption || content?.documentMessage?.caption;
  if (!text?.trim()) return null;
  const senderId = message.key.participantAlt || message.key.participant || message.key.remoteJidAlt || jid;
  const timestamp = Number(message.messageTimestamp);
  if (!Number.isFinite(timestamp) || timestamp <= 0) return null;
  return {
    text: text.slice(0, 65536),
    sender: (message.pushName || senderId.split('@')[0]).slice(0, 255),
    group: jid.endsWith('@g.us') ? (groupName || jid).slice(0, 255) : '',
    id: `${jid}:${message.key.id}`.slice(0, 255), timestamp,
  };
}
