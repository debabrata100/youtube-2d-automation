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
 *
 * Optional "designs": new voices from a description (Voice Design). Each design is one request that returns three
 * preview voices reading the same text, charged once for the text's characters; written as <label>-1..3.mp3 with their
 * generated_voice_id in the ledger, so the chosen one can be saved to the account afterwards.
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';

type Variant = { label: string; voice: string; model: string; voiceSettings: Record<string, number | boolean>; seed?: number; timestamps?: boolean };
type Design = { label: string; description: string; model: string; seed?: number; guidance_scale?: number; loudness?: number };
type Plan = { text: string; variants: Variant[]; designs?: Design[]; note?: string };

const args = process.argv.slice(2);
const opt = (k: string) => { const i = args.indexOf(k); return i >= 0 ? args[i + 1] : undefined; };
const planPath = opt('--plan');
if (!planPath) throw Error('Usage: voice:test -- --plan voice-tests/<plan>.json [--authorize-paid-tts --max-characters <n> --output jobs/<new-dir>]');
const plan: Plan = JSON.parse(readFileSync(planPath, 'utf8'));
const key = process.env.ELEVENLABS_API_KEY ?? '';
const API = 'https://api.elevenlabs.io/v1';
const safe = (s: string) => (key ? s.split(key).join('[key]') : s).replace(/[\u0000-\u001f]/g, ' ').slice(0, 300);
const designs = plan.designs ?? [];
for (const d of designs) if (!/^[a-z0-9-]+$/.test(d.label) || !/^[a-z0-9_]+$/.test(d.model) || d.description.length < 20 || d.description.length > 1000) throw Error(`bad design ${d.label}`);
if (designs.length && (plan.text.length < 100 || plan.text.length > 1000)) throw Error('Voice Design needs a text of 100-1000 characters');
for (const v of plan.variants) if (!/^[a-zA-Z0-9]{20}$/.test(v.voice) || !/^[a-z0-9_]+$/.test(v.model) || !/^[a-z0-9-]+$/.test(v.label)) throw Error(`bad variant ${v.label}`);
const chars = plan.text.length * (plan.variants.length + designs.length);

function wav(pcm: Uint8Array, sr = 24000) {
  const h = Buffer.alloc(44);
  h.write('RIFF', 0); h.writeUInt32LE(36 + pcm.length, 4); h.write('WAVE', 8); h.write('fmt ', 12); h.writeUInt32LE(16, 16);
  h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22); h.writeUInt32LE(sr, 24); h.writeUInt32LE(sr * 2, 28); h.writeUInt16LE(2, 32);
  h.writeUInt16LE(16, 34); h.write('data', 36); h.writeUInt32LE(pcm.length, 40);
  return Buffer.concat([h, Buffer.from(pcm)]);
}

async function main() {
  if (!key) throw Error('ELEVENLABS_API_KEY is not set (.env)');
  console.log(`${plan.variants.length} readings + ${designs.length} voice designs (3 previews each) x ${plan.text.length} characters = ${chars} characters`);
  if (!args.includes('--authorize-paid-tts')) {                       // dry run: free GETs only
    for (const v of plan.variants) {
      const r = await fetch(`${API}/voices/${v.voice}`, { method: 'GET', headers: { 'xi-api-key': key }, redirect: 'error' });
      const name = r.ok ? String(((await r.json()) as { name?: string }).name ?? '?').slice(0, 60) : `HTTP ${r.status}`;
      console.log(`  ${v.label.padEnd(12)} ${v.model.padEnd(24)} voice ${v.voice}: ${name}`);
    }
    for (const d of designs) console.log(`  ${d.label.padEnd(12)} ${d.model.padEnd(24)} new voice: ${d.description.slice(0, 70)}…`);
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
    const r = await fetch(`${API}/text-to-speech/${v.voice}${v.timestamps ? '/with-timestamps' : ''}?output_format=pcm_24000`, {
      method: 'POST', headers: { 'xi-api-key': key, 'content-type': 'application/json', ...(v.timestamps ? {} : { accept: 'audio/pcm' }) }, body: JSON.stringify(body), redirect: 'error',
    });
    const rid = r.headers.get('request-id') ?? undefined;
    if (!r.ok) { ledger.push({ label: v.label, model: v.model, voice: v.voice, status: r.status, requestId: rid, error: safe(await r.text()) }); save(); throw Error(`${v.label}: HTTP ${r.status} (stopped; no retry)`); }
    let pcm: Uint8Array, aligned: number | undefined;
    if (v.timestamps) {                                                  // JSON: base64 audio + per-character alignment
      const raw = await r.text(); writeFileSync(path.join(out, `${v.label}.response.json`), raw);
      const j = JSON.parse(raw) as { audio_base64?: string; alignment?: { characters?: string[]; character_start_times_seconds?: number[] } | null };
      pcm = new Uint8Array(Buffer.from(j.audio_base64 ?? '', 'base64'));
      aligned = j.alignment?.characters?.length ?? 0;
      writeFileSync(path.join(out, `${v.label}.alignment.json`), JSON.stringify(j.alignment ?? null));
    } else pcm = new Uint8Array(await r.arrayBuffer());
    writeFileSync(path.join(out, `${v.label}.wav`), wav(pcm));
    ledger.push({ label: v.label, model: v.model, voice: v.voice, status: r.status, requestId: rid, seconds: +(pcm.length / 48000).toFixed(2), ...(v.timestamps ? { alignedCharacters: aligned, textCharacters: plan.text.length } : {}) });
    save(); console.log(`  ${v.label}: ${(pcm.length / 48000).toFixed(1)} s, request ${rid ?? '?'}${v.timestamps ? `, timestamps for ${aligned} of ${plan.text.length} characters` : ''}`);
  }
  for (const d of designs) {
    const body = { voice_description: d.description, text: plan.text, model_id: d.model, ...(d.seed !== undefined ? { seed: d.seed } : {}),
      ...(d.guidance_scale !== undefined ? { guidance_scale: d.guidance_scale } : {}), ...(d.loudness !== undefined ? { loudness: d.loudness } : {}) };
    const r = await fetch(`${API}/text-to-voice/design?output_format=mp3_44100_128`, {
      method: 'POST', headers: { 'xi-api-key': key, 'content-type': 'application/json' }, body: JSON.stringify(body), redirect: 'error',
    });
    const rid = r.headers.get('request-id') ?? undefined;
    if (!r.ok) { ledger.push({ label: d.label, model: d.model, design: true, status: r.status, requestId: rid, error: safe(await r.text()) }); save(); throw Error(`${d.label}: HTTP ${r.status} (stopped; no retry)`); }
    const j = (await r.json()) as { previews?: { generated_voice_id: string; audio_base_64: string; duration_secs?: number }[] };
    const previews = (j.previews ?? []).map((p, k) => {
      writeFileSync(path.join(out, `${d.label}-${k + 1}.mp3`), Buffer.from(p.audio_base_64, 'base64'));
      return { file: `${d.label}-${k + 1}.mp3`, generatedVoiceId: p.generated_voice_id, seconds: p.duration_secs };
    });
    ledger.push({ label: d.label, model: d.model, design: true, description: d.description, status: r.status, requestId: rid, previews });
    save(); console.log(`  ${d.label}: ${previews.length} previews, request ${rid ?? '?'}`);
  }
  console.log(`done: ${plan.variants.length + designs.length} paid requests, ${chars} characters -> ${out}`);
}
main().catch((e) => { console.error(safe(String(e instanceof Error ? e.message : e))); process.exit(1); });
