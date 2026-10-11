import fs from 'node:fs';
import path from 'node:path';
import { randomUUID, randomBytes, createCipheriv, createDecipheriv, createHash } from 'node:crypto';
import { createInboxQueue } from './inbox.mjs';
import makeWASocket, { Browsers, DisconnectReason } from '@whiskeysockets/baileys';
import pino from 'pino';
import QRCode from 'qrcode';
import { createAuth, incomingBatch } from './session.mjs';
import { persistenceError, initializationMessage } from './persistence.mjs';

const [userId, directory] = process.argv.slice(2);
if (!/^[1-9]\d*$/.test(userId || '') || !directory) throw new Error('Expected a user ID and session directory.');
const file = name => path.join(directory, name);
const token = fs.readFileSync(file('socket.token'), 'utf8').trim();
const port = Number(process.env.PORT || 8000);
const endpoint = `http://127.0.0.1:${port}/api/internal/whatsapp/socket/${userId}/`;
const logger = pino({ level: 'silent' }); // Never log encryption keys, QR tokens, or message bodies.
let socket, auth, connected = false, stopping = false, controlBusy = false, loggingOut = false;
let reconnects = 0, generation = 0, pairingOperation = '', loginReady = false;
let started = Date.now(), reconnectTimer;
const scanSinceFile=file('scan_since.txt');
if(!fs.existsSync(scanSinceFile))fs.writeFileSync(scanSinceFile,String(Math.floor(started/1000)-300),{mode:0o600});
const scanSince=Number(fs.readFileSync(scanSinceFile,'utf8')) || Math.floor(started/1000);
const groups = new Map();
let pendingQueueSave = Promise.resolve();
let persistedQueueHash = null;

function saveDurableQueue(rows) {
  const write = pendingQueueSave.then(async () => {
    const serialized = JSON.stringify(rows);
    const hash = createHash('sha256').update(serialized).digest('hex');
    if (hash === persistedQueueHash) return;
    await api('PUT', { queue: rows });
    persistedQueueHash = hash;
  });
  pendingQueueSave = write.catch(() => {});
  return write;
}

// Local encrypted outbox survives worker restarts on this filesystem.
const inboxKeyPath=file('inbox.key');
if(!fs.existsSync(inboxKeyPath)) fs.writeFileSync(inboxKeyPath,randomBytes(32),{mode:0o600,flag:'wx'});
const inboxKey=fs.readFileSync(inboxKeyPath);
const inbox=createInboxQueue({
  load() {
    if(!fs.existsSync(file('inbox.enc'))) return [];
    const bytes=fs.readFileSync(file('inbox.enc'));
    const decipher=createDecipheriv('aes-256-gcm',inboxKey,bytes.subarray(0,12));decipher.setAuthTag(bytes.subarray(12,28));
    return JSON.parse(Buffer.concat([decipher.update(bytes.subarray(28)),decipher.final()]).toString('utf8'));
  },
  save(rows) {
    const iv=randomBytes(12), cipher=createCipheriv('aes-256-gcm',inboxKey,iv);
    const bytes=Buffer.concat([cipher.update(JSON.stringify(rows)),cipher.final()]);
    write('inbox.enc',Buffer.concat([iv,cipher.getAuthTag(),bytes]));
    void saveDurableQueue(rows);
  },
  async deliver(payload) {
    let group=payload.group;
    if(group) {
      if(!groups.has(group)) {
        const metadata=await Promise.race([socket?.groupMetadata(group).catch(()=>null),new Promise(r=>setTimeout(()=>r(null),2000))]);
        if(groups.size>=100) groups.delete(groups.keys().next().value);
        groups.set(group,metadata?.subject || group);
      }
      group=groups.get(group);
    }
    await api('POST',{...payload,group});
  },
  onError(error,count) {status('scan_delayed',`Saving ${count} queued message(s) is delayed. ${error.permanent?'Restart after fixing the service connection.':'Cue will retry automatically.'}`);},
});

function read(name) {
  try { return JSON.parse(fs.readFileSync(file(name), 'utf8')); } catch { return {}; }
}
function write(name, value) {
  const temporary = file(`${name}.${randomUUID()}.tmp`);
  fs.writeFileSync(temporary, value);
  fs.renameSync(temporary, file(name));
}
function remove(name) { fs.rmSync(file(name), { force: true }); }
function heartbeat() { write('heartbeat.txt', String(Date.now() / 1000)); }
function status(state, detail) {
  write('status.json', JSON.stringify({ status: state, detail, timestamp: Date.now() / 1000 }));
  heartbeat();
  console.log(`[WHATSAPP SOCKET] user=${userId} status=${state}`);
}

async function api(method, data) {
  for (let attempt = 0; attempt < 5; attempt++) {
    try {
      const response = await fetch(endpoint, {
        method, headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
        body: data === undefined ? undefined : JSON.stringify(data), signal: AbortSignal.timeout(10000),
      });
      if (!response.ok) {
        const body = await response.json().catch(() => null);
        throw persistenceError(response.status, body);
      }
      return await response.json();
    } catch (error) {
      if (error.permanent || attempt === 4) throw error;
      await new Promise(resolve => setTimeout(resolve, 1000 * (attempt + 1)));
    }
  }
}

function finish(detail, failed = false) {
  if (stopping) return;
  stopping = true;
  inbox.stop();
  connected = false;
  clearInterval(controlTimer);
  clearTimeout(reconnectTimer);
  remove('connected.flag'); remove('qr_code.png'); remove('pair_code.txt');
  status(failed ? 'error' : 'disconnected', detail);
  socket?.end(new Error('Cue worker stopped'));
  // Do not remove daemon.pid: the parent owns process identity and may still
  // be recording it. process_running validates it after this process exits.
  setTimeout(() => process.exit(failed ? 1 : 0), 100).unref();
}

async function requestPairing() {
  if (!socket || !loginReady || connected || stopping || auth.state.creds.registered) return;
  const operation = read('operation.json');
  if (operation.mode !== 'pair' || pairingOperation === operation.request_id) return;
  const request = read('phone_request.txt');
  if (!request.phone) return;
  pairingOperation = operation.request_id;
  remove('phone_request.txt'); remove('qr_code.png');
  status('pairing_requested', 'Requesting your WhatsApp linking code…');
  try {
    const code = await socket.requestPairingCode(request.phone.replace(/\D/g, ''));
    if (stopping || read('operation.json').request_id !== pairingOperation) return;
    write('pair_code.txt', code.replace(/(.{4})(.{4})/, '$1-$2'));
    status('pair_code_ready', 'Enter this code in WhatsApp on your phone.');
  } catch {
    status('pairing_failed', 'WhatsApp could not issue a pairing code. Check the number or try QR linking.');
  }
}

async function open() {
  if (stopping) return;
  const current = ++generation;
  loginReady = false;
  socket = makeWASocket({
    auth: auth.state, logger, browser: Browsers.ubuntu('Chrome'),
    syncFullHistory: false, shouldSyncHistoryMessage: () => false,
    markOnlineOnConnect: false, enableRecentMessageCache: false,
    getMessage: async () => undefined,
  });
  const activeSocket = socket;
  activeSocket.ev.on('creds.update', () => auth.save().catch(() => finish('Could not save WhatsApp session keys. Retry linking.', true)));
  activeSocket.ev.on('connection.update', update => {
    void (async () => {
      if (stopping || current !== generation) return;
      if (update.isNewLogin) {
        remove('qr_code.png'); remove('pair_code.txt');
        status('connecting', 'Finishing WhatsApp setup…');
      }
      if (update.qr) {
        loginReady = true;
        if (read('operation.json').mode === 'pair') await requestPairing();
        else {
          const image = await QRCode.toBuffer(update.qr, { type: 'png', margin: 2, width: 280 });
          if (stopping || current !== generation || read('operation.json').mode === 'pair') return;
          write('qr_code.png', image);
          status('qr_ready', 'Scan this QR code from Linked devices in WhatsApp.');
        }
      }
      if (update.connection === 'open') {
        await auth.save();
        if (stopping || current !== generation) return;
        connected = true; reconnects = 0;
        write('connected.flag', 'connected');
        remove('qr_code.png'); remove('pair_code.txt');
        status('connected', 'Connected and listening for new WhatsApp messages.');
        void inbox.start();
        console.log(`[WHATSAPP SOCKET] memory_rss_mb=${Math.round(process.memoryUsage().rss / 1024 / 1024)}`);
      }
      if (update.connection === 'close') {
        connected = false; loginReady = false; remove('connected.flag');
        if (loggingOut) return;
        started = Date.now();
        const reason = update.lastDisconnect?.error?.output?.statusCode;
        console.log(`[WHATSAPP SOCKET] user=${userId} connection_closed code=${Number(reason) || 'unknown'}`);
        if (reason === DisconnectReason.loggedOut) {
          await api('DELETE');
          return finish('WhatsApp was unlinked. Generate a new QR code to reconnect.', true);
        }
        if (++reconnects > 5) return finish('WhatsApp could not reconnect. Try linking again.', true);
        const finishingSetup = reason === DisconnectReason.restartRequired;
        if (finishingSetup) { remove('qr_code.png'); remove('pair_code.txt'); }
        status(finishingSetup ? 'connecting' : 'reconnecting',
          finishingSetup ? 'Finishing WhatsApp setup…' : 'Reconnecting to WhatsApp…');
        clearTimeout(reconnectTimer);
        // WhatsApp requires a new socket after the initial QR scan (515).
        reconnectTimer = setTimeout(() => void open().catch(() => finish('WhatsApp startup failed. Retry linking.', true)),
          reason === DisconnectReason.restartRequired ? 500 : Math.min(30000, 2000 * reconnects));
      }
    })().catch(() => finish('WhatsApp connection failed. Check the service logs and retry.', true));
  });
  activeSocket.ev.on('messages.upsert', ({ messages, type }) => {
    if (stopping || current !== generation) return;
    const batch = incomingBatch(messages, type, scanSince, auth.contactNames, auth.contactLinks);
    if (batch.length) {
      try { inbox.enqueue(batch); }
      catch { finish('Pending WhatsApp inbox is full or could not be saved. Existing queued messages are retained.', true); }
    }
  });
  activeSocket.ev.on('messages.update', updates => {
    if (stopping || current !== generation) return;
    for (const update of updates || []) {
      const editedInner = update.update?.message?.editedMessage?.message || update.update?.message?.protocolMessage?.editedMessage;
      const targetId = update.key?.id;
      if (editedInner && targetId) {
        const fakeMessage = {
          key: update.key,
          message: editedInner,
          messageTimestamp: update.update?.messageTimestamp || Math.floor(Date.now() / 1000),
          pushName: update.pushName,
        };
        const payload = incomingMessage(fakeMessage, '', auth.contactNames, auth.contactLinks);
        if (payload) {
          payload.id = `${update.key?.remoteJid || ''}:${targetId}`.slice(0, 255);
          payload.is_edit = true;
          try { inbox.enqueue([payload]); }
          catch { finish('Pending WhatsApp inbox is full or could not be saved. Existing queued messages are retained.', true); }
        }
      }
    }
  });
  activeSocket.ev.on('contacts.upsert', contacts => {
    if (!stopping && current === generation) void auth.rememberContacts(contacts).catch(() => status('scan_delayed', 'Cue could not save updated contact names. It will keep using available names.'));
  });
  activeSocket.ev.on('contacts.update', contacts => {
    if (!stopping && current === generation) void auth.rememberContacts(contacts).catch(() => status('scan_delayed', 'Cue could not save updated contact names. It will keep using available names.'));
  });
  activeSocket.ev.on('messaging-history.set', ({ contacts, lidPnMappings }) => {
    if (!stopping && current === generation) void auth.rememberContacts(contacts, lidPnMappings).catch(() => status('scan_delayed', 'Cue could not save updated contact names. It will keep using available names.'));
  });
  activeSocket.ev.on('lid-mapping.update', mapping => {
    if (!stopping && current === generation) void auth.rememberContacts([], [mapping]).catch(() => status('scan_delayed', 'Cue could not save updated contact names. It will keep using available names.'));
  });
}

const controlTimer = setInterval(() => {
  heartbeat();
  if (controlBusy || stopping) return;
  controlBusy = true;
  void (async () => {
    if (fs.existsSync(file('logout.flag'))) {
      loggingOut = true;
      try {
        await socket?.logout();
        await api('DELETE');
        write('logout_complete.flag', 'done');
      } catch { write('logout_failed.flag', 'failed'); }
      remove('logout.flag');
      remove('inbox.enc');
      remove('inbox.key');
      return finish('WhatsApp disconnected.');
    }
    if (fs.existsSync(file('stop.flag'))) return finish('WhatsApp worker stopped.');
    const operation = read('operation.json');
    if (!connected && Date.now() - Math.max(started, (operation.timestamp || 0) * 1000) > 180000) {
      return finish('WhatsApp linking expired. Generate a new QR code to retry.', true);
    }
    await requestPairing();
  })().catch(() => finish('WhatsApp control request failed. Retry linking.', true))
    .finally(() => { controlBusy = false; });
}, 1000);

process.on('SIGTERM', () => finish('WhatsApp worker stopped.'));
process.on('SIGINT', () => finish('WhatsApp worker stopped.'));
process.on('uncaughtException', () => finish('WhatsApp worker failed. Retry linking.', true));
process.on('unhandledRejection', () => finish('WhatsApp worker failed. Retry linking.', true));
status('initializing', 'Starting WhatsApp connection…');
let startupStage = 'restore';
try {
  const { state, queue: restoredQueue } = await api('GET');
  startupStage = 'socket';
  auth = createAuth(state, state => api('PUT', { state }), changes => api('PATCH', changes));
  persistedQueueHash = createHash('sha256').update(JSON.stringify(Array.isArray(restoredQueue) ? restoredQueue : [])).digest('hex');
  if (Array.isArray(restoredQueue) && restoredQueue.length) {
    inbox.enqueue(restoredQueue);
  }
  await open();
} catch (error) {
  console.error(`[WHATSAPP SOCKET] initialization_failed stage=${startupStage} http_status=${Number(error?.status) || 'none'}`);
  finish(initializationMessage(error, startupStage), true);
}
