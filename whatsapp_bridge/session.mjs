import { BufferJSON, initAuthCreds, proto, normalizeMessageContent } from '@whiskeysockets/baileys';
import { createHash } from 'node:crypto';

// Persist keys in Cue's encrypted PostgreSQL row, never in Render's temporary
// filesystem. Signal key writes must finish before their caller continues.
export function createAuth(serialized, persist, persistChanges = null) {
  const saved = serialized ? JSON.parse(serialized, BufferJSON.reviver) : {};
  const creds = saved.creds || initAuthCreds();
  const records = saved.keys || {};
  const contactNames = records['cue-contact-names'] ||= {};
  const contactLinks = records['cue-contact-links'] ||= {};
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
    contactLinks,
    async rememberContacts(contacts, mappings = []) {
      let changed = false;
      const relatedIds = values => {
        const ids = new Set(values.filter(id => typeof id === 'string' && id.length > 0 && id.length <= 255));
        const pending = [...ids];
        while (pending.length && ids.size < 12) {
          for (const linked of contactLinks[pending.shift()] || []) {
            if (typeof linked === 'string' && linked.length <= 255 && !ids.has(linked)) {
              ids.add(linked); pending.push(linked);
            }
          }
        }
        return [...ids];
      };
      const link = values => {
        const ids = relatedIds(values);
        for (const id of ids) {
          const old = contactLinks[id] || [];
          const next = [...new Set([...old, ...ids.filter(other => other !== id)])];
          if (next.length !== old.length) { contactLinks[id] = next; changed = true; }
        }
        const savedName = ids.map(id => contactNames[id]).find(Boolean);
        if (savedName) for (const id of ids) {
          if (contactNames[id] !== savedName) { contactNames[id] = savedName; changed = true; }
        }
        return ids;
      };
      for (const mapping of mappings || []) link([mapping?.lid, mapping?.pn]);
      for (const contact of contacts || []) {
        // `name` is the linked account's saved contact label. `notify` is the
        // sender's own profile name and is already available on each message.
        const name = typeof contact?.name === 'string' ? contact.name.trim().slice(0, 255) : '';
        const ids = link([contact?.id, contact?.lid, contact?.phoneNumber]);
        if (!name) continue;
        for (const id of ids) {
          if (contactNames[id] !== name) { contactNames[id] = name; changed = true; }
        }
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

export function incomingMessage(message, groupName = '', contactNames = {}, contactLinks = {}) {
  const jid = message.key?.remoteJid || '';
  if (message.key?.fromMe || !message.key?.id || !jid || jid.endsWith('@broadcast') || jid.endsWith('@newsletter')) return null;

  let isEdit = false;
  let targetId = message.key.id;
  let rawMessage = message.message;

  // Unwrap protocol edits (type 14 = MESSAGE_EDIT) or nested editedMessage
  const protoMsg = rawMessage?.protocolMessage || rawMessage?.ephemeralMessage?.message?.protocolMessage;
  if (protoMsg && (protoMsg.type === 14 || protoMsg.type === proto.Message.ProtocolMessage?.Type?.MESSAGE_EDIT)) {
    if (protoMsg.key?.id && protoMsg.editedMessage) {
      isEdit = true;
      targetId = protoMsg.key.id;
      rawMessage = protoMsg.editedMessage;
    }
  } else if (rawMessage?.editedMessage?.message) {
    isEdit = true;
    rawMessage = rawMessage.editedMessage.message;
  }

  const content = normalizeMessageContent(rawMessage);
  const text = content?.conversation || content?.extendedTextMessage?.text ||
    content?.imageMessage?.caption || content?.videoMessage?.caption || content?.documentMessage?.caption;
  if (!text?.trim()) return null;
  const senderId = message.key.participantAlt || message.key.participant || message.key.remoteJidAlt || jid;
  const savedName = [message.key.participantAlt, message.key.participant, message.key.remoteJidAlt, jid]
    .map(id => id && contactNames[id]).find(Boolean);
  const contactIds = [message.key.participantAlt, message.key.participant, message.key.remoteJidAlt, jid]
    .filter(id => typeof id === 'string');
  const phoneJid = [...contactIds, ...contactIds.flatMap(id => contactLinks[id] || [])]
    .find(id => /^\d+@s\.whatsapp\.net$/.test(id));
  const phone = phoneJid ? `+${phoneJid.split('@')[0]}` : '';
  const profileName = typeof message.pushName === 'string'
    ? message.pushName.trim().replace(/^~\s*/, '').trim() : '';
  const timestamp = Number(message.messageTimestamp);
  if (!Number.isFinite(timestamp) || timestamp <= 0) return null;
  const payload = {
    text: text.slice(0, 65536),
    sender: (savedName || (profileName && phone ? `${profileName} (${phone})` : profileName || phone || senderId.split('@')[0])).slice(0, 255),
    group: jid.endsWith('@g.us') ? (groupName || jid).slice(0, 255) : '',
    id: `${jid}:${targetId}`.slice(0, 255), timestamp,
  };
  if (isEdit) payload.is_edit = true;
  return payload;
}

export function incomingBatch(messages,type,since,contactNames = {}, contactLinks = {}) {
  if(!['notify','append'].includes(type))return [];
  return messages.map(message=>incomingMessage(message, '', contactNames, contactLinks)).filter(payload=>payload && (type==='notify' || payload.timestamp>=since));
}
