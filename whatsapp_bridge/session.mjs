import { BufferJSON, initAuthCreds, proto, normalizeMessageContent } from '@whiskeysockets/baileys';
import { createHash } from 'node:crypto';

// Persist keys in Cue's encrypted PostgreSQL row, never in Render's temporary
// filesystem. Signal key writes must finish before their caller continues.
export function createAuth(serialized, persist, persistChanges = null) {
  const saved = serialized ? JSON.parse(serialized, BufferJSON.reviver) : {};
  const creds = saved.creds || initAuthCreds();
  const records = saved.keys || {};
  const contactNames = records['cue-contact-names'] ||= {};
  let pending = Promise.resolve();
  const encode = () => JSON.stringify({ creds, keys: records }, BufferJSON.replacer);
  const digest = value => createHash('sha256').update(value).digest('hex');
  let persistedHash = serialized ? digest(encode()) : null;
  let durable = serialized ? JSON.parse(encode()) : null;
  function save() {
    const write = pending.then(async () => {
      // Read the latest state when this queued save runs. Overlapping updates
      // can share a durable snapshot, and unchanged events need no DB write.
      const snapshot = encode();
      const hash = digest(snapshot);
      if (hash === persistedHash) return;
      const current = JSON.parse(snapshot);
      if (persistChanges && durable?.creds?.registered) {
        const changes = { keys: {} };
        if (JSON.stringify(current.creds) !== JSON.stringify(durable.creds)) changes.creds = current.creds;
        const oldKeys = durable.keys || {};
        for (const type of new Set([...Object.keys(oldKeys), ...Object.keys(current.keys)])) {
          const before = oldKeys[type] || {}, after = current.keys[type] || {};
          for (const id of new Set([...Object.keys(before), ...Object.keys(after)])) {
            if (JSON.stringify(before[id]) !== JSON.stringify(after[id])) {
              changes.keys[type] ||= {};
              changes.keys[type][id] = Object.hasOwn(after, id) ? after[id] : null;
            }
          }
        }
        if (changes.creds || Object.keys(changes.keys).length) await persistChanges(changes);
      } else {
        await persist(snapshot);
      }
      // Failed saves must remain retryable; acknowledge only durable state.
      persistedHash = hash;
      durable = current.creds.registered ? current : null;
    });
    pending = write.catch(() => {});
    return write;
  }
  return {
    save,
    contactNames,
    async rememberContacts(contacts) {
      let changed = false;
      for (const contact of contacts || []) {
        const id = typeof contact?.id === 'string' ? contact.id : '';
        // `name` is the linked account's saved contact label. `notify` is the
        // sender's own profile name and is already available on each message.
        const name = typeof contact?.name === 'string' ? contact.name.trim().slice(0, 255) : '';
        if (!id || !name || contactNames[id] === name) continue;
        contactNames[id] = name;
        changed = true;
      }
      if (changed) await save();
    },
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

export function incomingMessage(message, groupName = '', contactNames = {}) {
  const jid = message.key?.remoteJid || '';
  if (message.key?.fromMe || !message.key?.id || !jid || jid.endsWith('@broadcast') || jid.endsWith('@newsletter')) return null;
  const content = normalizeMessageContent(message.message);
  const text = content?.conversation || content?.extendedTextMessage?.text ||
    content?.imageMessage?.caption || content?.videoMessage?.caption || content?.documentMessage?.caption;
  if (!text?.trim()) return null;
  const senderId = message.key.participantAlt || message.key.participant || message.key.remoteJidAlt || jid;
  const savedName = [message.key.participantAlt, message.key.participant, message.key.remoteJidAlt, jid]
    .map(id => id && contactNames[id]).find(Boolean);
  const profileName = typeof message.pushName === 'string' && message.pushName.trim() !== '~'
    ? message.pushName.trim() : '';
  const timestamp = Number(message.messageTimestamp);
  if (!Number.isFinite(timestamp) || timestamp <= 0) return null;
  return {
    text: text.slice(0, 65536),
    sender: (savedName || profileName || senderId.split('@')[0]).slice(0, 255),
    group: jid.endsWith('@g.us') ? (groupName || jid).slice(0, 255) : '',
    id: `${jid}:${message.key.id}`.slice(0, 255), timestamp,
  };
}

export function incomingBatch(messages,type,since,contactNames = {}) {
  if(!['notify','append'].includes(type))return [];
  return messages.map(message=>incomingMessage(message, '', contactNames)).filter(payload=>payload && (type==='notify' || payload.timestamp>=since));
}
