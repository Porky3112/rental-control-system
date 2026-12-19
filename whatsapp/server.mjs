// Private newline-delimited protocol with the FastAPI parent. Never log pairing material.
import {createInterface} from 'node:readline';
import {mkdir} from 'node:fs/promises';
import {DatabaseSync} from 'node:sqlite';
import makeSocket, {DisconnectReason, useMultiFileAuthState} from 'baileys';
import QRCode from 'qrcode';

process.umask(0o077);
const root = process.argv[2];
if (!root) throw Error('Missing session directory');
await mkdir(root, {recursive:true, mode:0o700});
const ledger = new DatabaseSync(root + '/outbox.sqlite');
ledger.exec('CREATE TABLE IF NOT EXISTS messages (id TEXT PRIMARY KEY, status TEXT NOT NULL)');
let socket, qr, state = 'offline', attempts = 0;
const account = () => socket?.user?.id?.split(/[:@]/)[0];

async function connect(pair) {
  if (socket || state === 'connecting') return;
  state = 'connecting';
  const auth = await useMultiFileAuthState(root + '/session');
  if (!auth.state.creds.me && !pair) { state = 'offline'; return; }
  const client = makeSocket({auth:auth.state, syncFullHistory:false,
    shouldSyncHistoryMessage:() => false, markOnlineOnConnect:false,
    shouldIgnoreJid:jid => jid.endsWith('@g.us')});
  socket = client;
  client.ev.on('creds.update', auth.saveCreds);
  client.ev.on('connection.update', update => {
    if (client !== socket) return;
    if (update.qr) { qr = update.qr; state = 'pairing'; }
    if (update.connection === 'open') { state = 'connected'; qr = null; attempts = 0; }
    if (update.connection === 'close') {
      socket = null;
      qr = null;
      state = 'offline';
      const reason = update.lastDisconnect?.error?.output?.statusCode;
      if (reason === DisconnectReason.loggedOut) state = 'logged_out';
      else if (auth.state.creds.me && attempts++ < 5)
        setTimeout(() => connect(false).catch(() => {state = 'offline';}), 2000 * attempts);
    }
  });
}

async function command(msg) {
  if (msg.action === 'ping') return {state};
  if (msg.action === 'pair') await connect(true);
  if (msg.action === 'status' && state === 'offline') await connect(false);
  if (msg.action === 'send' && state === 'offline') await connect(false);
  if (state === 'connected' && '+' + account() !== msg.from) return {state:'mismatch'};
  if (msg.action === 'send' && state === 'connected') {
    if (!/^\+[1-9]\d{7,14}$/.test(msg.to) || !msg.id || !msg.text) throw Error();
    const previous = ledger.prepare('SELECT status FROM messages WHERE id=?').get(msg.id);
    if (previous) return {state:previous.status};
    ledger.prepare('INSERT INTO messages VALUES (?,?)').run(msg.id,'review');
    const content = msg.attachment
      ? {document:{url:msg.attachment}, mimetype:'application/pdf', fileName:'documento.pdf', caption:msg.text}
      : {text:msg.text};
    await socket.sendMessage(msg.to.slice(1) + '@s.whatsapp.net', content);
    ledger.prepare('UPDATE messages SET status=? WHERE id=?').run('accepted',msg.id);
    return {state:'accepted'};
  }
  return {state, qr:qr && msg.action !== 'send' ? await QRCode.toDataURL(qr, {width:300}) : null};
}

const lines = createInterface({input:process.stdin});
lines.on('close', () => process.exit(0));
for await (const line of lines) {
  let result;
  try { result = await command(JSON.parse(line)); }
  catch { result = {state:'failed'}; }
  process.stdout.write('REPLY ' + JSON.stringify(result) + '\n');
}
