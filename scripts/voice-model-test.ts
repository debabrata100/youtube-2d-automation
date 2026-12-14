/**
 * Paid voice/model comparison: the same text read by several ElevenLabs voice + model variants, one request each.
 *
 *   npm run voice:test -- --plan voice-tests/<plan>.json                       dry run: free voice checks + cost, no audio
 *   npm run voice:test -- --plan voice-tests/<plan>.json --authorize-paid-tts --max-characters <n> --output jobs/<new-dir>
 *
 * Safety: refuses without --authorize-paid-tts, refuses if the total characters exceed --max-characters, refuses an
 * existing output folder, makes exactly one request per variant, never retries, stops at the first error. The API key
 * comes from ELEVENLABS_API_KEY (.env) and is never printed or written.
 * Output: <label>.wav per variant (24 kHz mono) and ledger.json (labels, models, characters, request ids).
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';

type Variant = { label: string; voice: string; model: string; voiceSettings: Record<string, number | boolean>; seed?: number };
type Plan = { text: string; variants: Variant[]; note?: string };

const args = process.argv.slice(2);
const opt = (k: string) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : undefined; };
const planPath = opt('--plan');
if (!planPath) throw Error('Usage: voice:test -- --plan voice-tests/<plan>.json [--authorize-paid-tts --max-characters <n> --output jobs/<new-dir>]');
const plan: Plan = JSON.parse(readFileSync(planPath, 'utf8'));
const key = process.env.ELEVENLABS_API_KEY ?? '';
const API = 'https://api.elevenlabs.io/v1';
const safe = (s: string) => (key ? s.split(key).join('[key]') : s).replace(/[\u0000-\u001f]/g, ' ').slice(0, 300);
for (const v of plan.variants) if (!/^[a-zA-Z0-9]{20}$/.test(v.voice) || !/^[a-z0-9_]+$/.test(v.model) || !/^[a-z0-9-]+$/.test(v.label)) throw Error(`bad variant ${v.label}`);
const chars = plan.text.length * plan.variants.length;

function wav(pcm: Uint8Array, sr = 24000) {
  const h = Buffer.alloc(44);
  h.write('RIFF', 0); h.writeUInt32LE(36 + pcm.length, 4); h.write('WAVE', 8); h.write('fmt ', 12); h.writeUInt32LE(16, 16);
  h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22); h.writeUInt32LE(sr, 24); h.writeUInt32LE(sr * 2, 28); h.writeUInt16LE(2, 32);
  h.writeUInt16LE(16, 34); h.write('data', 36); h.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([h, Buffer.from(pcm)]);
}

async function main() {
  if (!key) throw Error('ELEVENLABS_API_KEY is not set (.env)');
  console.log(`${plan.variants.length} variants x ${plan.text.length} characters = ${chars} characters`);
  if (!args.includes('--authorize-paid-tts')) {                       // dry run: free GETs only
    for (const v of plan.variants) {
      const r = await fetch(`${API}/voices/${v.voice}`, { method: 'GET', headers: { 'xi-api-key': key }, redirect: 'error' });
      const name = r.ok ? String(((await r.json()) as { name?: string }).name ?? '?').slice(0, 60) : `HTTP ${r.status}`;
      console.log(`  ${v.label.padEnd(12)} ${v.model.padEnd(24)} voice ${v.voice}: ${name}`);
    }
    console.log('Dry run only: no audio made. Add --authorize-paid-tts --max-characters <n> --output jobs/<new-dir> to run.');
    return;
  }
  const max = Number(opt('--max-characters')); const out = opt('--output');
  if (!(max > 0) || chars > max) throw Error(`refusing: ${chars} characters, --max-characters ${opt('--max-characters')}`);
  if (!out || existsSync(out)) throw Error('refusing: --output must be a new folder');
  mkdirSync(out, { recursive: true });
  const ledger: Record<string, unknown>[] = [];
  const save = () => writeFileSync(path.join(out, 'ledger.json'), JSON.stringify({ planPath, characters: plan.text.length, variants: ledger }, null, 1) + '\n');
  for (const v of plan.variants) {
    const body = { text: plan.text, model_id: v.model, voice_settings: v.voiceSettings, ...(v.seed !== undefined ? { seed: v.seed } : {}) };
    const r = await fetch(`${API}/text-to-speech/${v.voice}?output_format=pcm_24000`, {
      method: 'POST', headers: { 'xi-api-key': key, 'content-type': 'application/json', accept: 'audio/pcm' }, body: JSON.stringify(body), redirect: 'error',
    });
    const rid = r.headers.get('request-id') ?? undefined;
    if (!r.ok) { ledger.push({ label: v.label, model: v.model, voice: v.voice, status: r.status, requestId: rid, error: safe(await r.text()) }); save(); throw Error(`${v.label}: HTTP ${r.status} (stopped; no retry)`); }
    const pcm = new Uint8Array(await r.arrayBuffer());
    writeFileSync(path.join(out, `${v.label}.wav`), wav(pcm));
    ledger.push({ label: v.label, model: v.model, voice: v.voice, status: r.status, requestId: rid, seconds: +(pcm.length / 48000).toFixed(2) });
    save(); console.log(`  ${v.label}: ${(pcm.length / 48000).toFixed(1)} s, request ${rid ?? '?'}`);
  }
  console.log(`done: ${plan.variants.length} paid requests, ${chars} characters -> ${out}`);
}
main().catch((e) => { console.error(safe(String(e instanceof Error ? e.message : e))); process.exit(1); });
