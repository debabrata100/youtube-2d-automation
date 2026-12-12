/** Prepare a dialogue-free film (M4.4) for the chunked render chain: no narration, no captions, no paid requests.
 * Mumble voices (sound ids "<who>-<kind>", e.g. rook-grr) are laid on the voice track, so music ducks under them like speech;
 * every other scene sound goes to the effects bus. Then: render-job-frames.ts <job> a b, and assemble-job.ts <job>.
 * Usage: prepare-silent-story --storyboard <json> --output <new-job> [--music none] */
import path from 'node:path';
import {parseArgs} from 'node:util';
import {mkdir, readFile, writeFile, copyFile} from 'node:fs/promises';
import {bundle} from '@remotion/bundler';
import {parseStoryboard} from '../src/engine/storyboard/schema';
import {storyboardDuration, storyboardTimeline} from '../src/engine/storyboard/timeline';
import {SAMPLE_RATE, encodeWav, synthSfx} from '../src/audio/synth';
import {validateAssetFiles} from './storyboard-assets';
import {prepareMix} from './lib/mix-audio';

const {values: o} = parseArgs({options: {storyboard: {type: 'string'}, output: {type: 'string'}, music: {type: 'string'}}});
if (!o.storyboard || !o.output) throw Error('Usage: prepare-silent-story --storyboard <json> --output <new-job> [--music none]');
const board = parseStoryboard(JSON.parse(await readFile(o.storyboard, 'utf8')));
await validateAssetFiles(board.assets);
const fps = board.format.fps, frames = storyboardDuration(board), seconds = frames / fps, timeline = storyboardTimeline(board);
const job = path.resolve(o.output);
await mkdir(path.dirname(job), {recursive: true}); await mkdir(job);
for (const dir of ['audio', 'reports', 'output', 'previews', 'public']) await mkdir(path.join(job, dir));
const json = (file: string, data: unknown) => writeFile(path.join(job, file), JSON.stringify(data, null, 2) + '\n');

const cues = board.scenes.flatMap((scene, i) => (scene.sounds ?? []).map(s => ({...s, startSeconds: (timeline[i].startFrame + Math.min(s.frame, scene.durationFrames - 1)) / fps})));
const isVoice = (id: string) => /^(arka|rook)-/.test(id);
// Voice track: the mumbles at their times (dB gain applied here), silence elsewhere.
const voice = new Float32Array(Math.ceil(seconds * SAMPLE_RATE)), speech: Array<[number, number]> = [];
for (const c of cues.filter(c => isVoice(c.sound))) {
  const clip = synthSfx(c.sound), at = Math.round(c.startSeconds * SAMPLE_RATE), g = 10 ** (c.gainDb / 20);
  for (let i = 0; i < clip.length && at + i < voice.length; i++) voice[at + i] += clip[i] * g;
  speech.push([+c.startSeconds.toFixed(3), +(c.startSeconds + clip.length / SAMPLE_RATE).toFixed(3)]);
}
// Licensed clips go on the same voice bus: decode the span with ffmpeg, apply gain and short fades, add at its time.
const {execFileSync} = await import('node:child_process');
for (const c of board.audio?.clips ?? []) {
  const i = board.scenes.findIndex(sc => sc.id === c.scene); if (i < 0) throw Error(`clip scene not found: ${c.scene}`);
  // pitch: semitones, keeping the length (resample up or down, then time-stretch back), so one laugh can voice several characters.
  const r = 2 ** ((c.pitch ?? 0) / 12), shift = c.pitch ? ['-af', `asetrate=${Math.round(SAMPLE_RATE * r)},aresample=${SAMPLE_RATE},atempo=${(1 / r).toFixed(5)}`] : [];
  const pcm = execFileSync('ffmpeg', ['-v', 'error', '-ss', String(c.from), '-t', String(c.to - c.from), '-i', path.resolve(c.file), ...shift, '-ac', '1', '-ar', String(SAMPLE_RATE), '-f', 'f32le', '-'], {maxBuffer: 1 << 28});
  const clip = new Float32Array(pcm.buffer, pcm.byteOffset, Math.floor(pcm.byteLength / 4)), g = 10 ** (c.gainDb / 20), f = Math.max(1, Math.round(c.fade * SAMPLE_RATE));
  const t0 = (timeline[i].startFrame + c.frame) / fps, at = Math.round(t0 * SAMPLE_RATE);
  for (let k = 0; k < clip.length && at + k < voice.length; k++) voice[at + k] += clip[k] * g * Math.min(1, k / f, (clip.length - k) / f);
  speech.push([+t0.toFixed(3), +(t0 + clip.length / SAMPLE_RATE).toFixed(3)]);
}
await writeFile(path.join(job, 'audio/narration.wav'), encodeWav(voice));
const sfx = cues.filter(c => !isVoice(c.sound)).map(c => ({sound: c.sound, startSeconds: c.startSeconds, gainDb: c.gainDb}));

const sceneStart = (id: string) => timeline[board.scenes.findIndex(s => s.id === id)].startFrame / fps;
const cueMusic = board.audio?.music === 'cues' && o.music !== 'none' ? {kind: 'cues' as const, crossfadeSeconds: board.audio.crossfadeSeconds, dropoutFloorDb: board.audio.dropoutFloorDb ?? -24, endFadeSeconds: board.audio.musicEndFadeSeconds ?? 1.6,
  cues: (board.audio.musicCues ?? []).map((c, i, all) => ({source: path.resolve(c.source), startSeconds: sceneStart(c.scene) + (c.frame ?? 0) / fps,
    endSeconds: c.until ? sceneStart(c.scene) + c.until / fps : i < all.length - 1 ? sceneStart(all[i + 1].scene) + (all[i + 1].frame ?? 0) / fps : seconds, offsetSeconds: c.offsetSeconds, loop: c.loop, gainDb: c.gainDb, levelDb: 0})),
  dropouts: (board.audio.musicDropouts ?? []).map(d => { const i = board.scenes.findIndex(s => s.id === d.scene), a = (timeline[i].startFrame + Math.min(d.frame, board.scenes[i].durationFrames - 1)) / fps; return [a, a + d.seconds] as [number, number]; })} : null;
const music = cueMusic ?? (board.audio?.music === 'generated-pad' && o.music !== 'none' ? {kind: 'generated' as const, seed: 1} : {kind: 'none' as const});
await prepareMix(job, {durationSeconds: seconds, narration: path.join(job, 'audio/narration.wav'), music, musicGainDb: board.audio?.musicGainDb ?? -16, duckRatio: board.audio?.duckRatio ?? 8,
  sfx, speech: speech.length ? speech : [[0, .5]], targetLufs: board.audio?.targetLufs ?? -14, truePeakDb: -1.5});

await json('storyboard.json', board); await json('source-storyboard.json', board); await json('narration-props.json', null);
const publicDir = path.join(job, 'public');
for (const asset of board.assets) { const dest = path.join(publicDir, asset.path); await mkdir(path.dirname(dest), {recursive: true}); await copyFile(path.resolve('assets', asset.path), dest); }
await bundle({entryPoint: path.resolve('src/storyboard-index.ts'), publicDir, outDir: path.join(job, 'bundle')});
await json('reports/prepare-report.json', {prepared: true, silent: true, frames, seconds, voiceLines: speech.length, effects: sfx.length, music: music.kind, paidRequests: 0});
console.log(JSON.stringify({job, prepared: true, frames, seconds, paidRequests: 0}));
