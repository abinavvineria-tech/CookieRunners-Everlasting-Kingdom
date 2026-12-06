// Direct Sekai MCP client (streamable HTTP) for agent-loop use.
// Reads the on-device OAuth token file; never prints token material.
// Usage: node scripts/sekai-client.mjs <tool> [jsonArgs] [--save outfile]
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { homedir } from 'node:os';
import { join } from 'node:path';

const PROFILE = process.env.HERMES_PROFILE || 'everbloom';
const tokenPath = join(homedir(), '.hermes', 'profiles', PROFILE, 'mcp-tokens', 'sekai.json');
if (!existsSync(tokenPath)) { console.error('SEKAI_TOKEN_FILE_MISSING'); process.exit(2); }
const tok = JSON.parse(readFileSync(tokenPath, 'utf8'));
const access = tok.access_token || tok.accessToken || tok.token;
if (!access) { console.error('SEKAI_NO_ACCESS_TOKEN keys=' + Object.keys(tok).join(',')); process.exit(2); }

const URL_ = 'https://mcp.sekai.ai/mcp';
let sessionId = null;
async function rpc(method, params, isNotif = false) {
  const headers = { 'content-type': 'application/json', accept: 'application/json, text/event-stream', authorization: `Bearer ${access}` };
  if (sessionId) headers['Mcp-Session-Id'] = sessionId;
  const res = await fetch(URL_, { method: 'POST', headers, body: JSON.stringify({ jsonrpc: '2.0', id: isNotif ? undefined : Math.floor(Math.random()*1e9), method, params }) });
  const sid = res.headers.get('mcp-session-id');
  if (sid) sessionId = sid;
  const text = await res.text();
  if (!text.trim()) return [];
  if (!res.ok) throw new Error(`HTTP ${res.status}: ${text.slice(0,500)}`);
  // SSE or plain JSON
  const lines = text.split('\n').filter(l => l.startsWith('data:')).map(l => l.slice(5).trim());
  const payloads = lines.length ? lines.map(l => { try { return JSON.parse(l); } catch { return l; } }) : [JSON.parse(text)];
  return payloads;
}
await rpc('initialize', { protocolVersion: '2025-06-18', capabilities: {}, clientInfo: { name: 'everbloom-agent', version: '1.0.0' } });
await rpc('notifications/initialized', {}, true);

const tool = process.argv[2];
const argsJson = process.argv[3] && !process.argv[3].startsWith('--') ? process.argv[3] : '{}';
const saveIdx = process.argv.indexOf('--save');
const out = await rpc('tools/call', { name: tool, arguments: JSON.parse(argsJson) });
// Extract text content
let texts = [];
for (const p of out) {
  const content = p?.result?.content || p?.result?.structuredContent || [];
  if (Array.isArray(content)) for (const c of content) if (c?.text) texts.push(c.text);
  else texts.push(JSON.stringify(content));
  if (p?.result?.structuredContent) texts.push(JSON.stringify(p.result.structuredContent));
  if (p?.error) texts.push('ERROR:' + JSON.stringify(p.error));
}
const joined = texts.join('\n');
if (saveIdx > -1) { writeFileSync(process.argv[saveIdx+1], joined); console.log(`saved ${joined.length} chars to ${process.argv[saveIdx+1]}`); }
console.log(joined.slice(0, 6000));
