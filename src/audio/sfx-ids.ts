/** Procedural sound-effect ids (synthesised in src/audio/synth.ts). Kept separate so schemas stay browser-safe. */
export const SFX_IDS = ['rumble', 'whoosh', 'boom', 'pop', 'bubble', 'sizzle', 'riser', 'tick', 'heartbeat', 'chime', 'crack', 'splash', 'tear', 'wind', 'ding', 'rewind', 'slam', 'boing', 'slide-up', 'slide-down', 'scratch', 'bonk', 'zip',
  // M4.4 comedy kit: our own meme-style stings and per-character mumble voices (no words, no samples).
  'sting', 'meme-boom', 'slurp', 'crickets', 'trombone', 'shutter', 'ping', 'send', 'thud',
  'arka-hmm', 'arka-huh', 'arka-ah', 'arka-heh', 'arka-grr', 'arka-babble', 'arka-nooo', 'arka-talk',
  'rook-hmm', 'rook-huh', 'rook-ah', 'rook-heh', 'rook-grr', 'rook-babble', 'rook-nooo', 'rook-talk',
  'arka-laugh', 'rook-laugh', 'pip-laugh', 'nova-laugh', 'arka-scream', 'pip-scream', 'nova-scream', 'pip-huh', 'pip-heh', 'nova-huh', 'rook-woo',
  'chase', 'drone', 'swirl', 'thruster', 'click'] as const;
export type SfxId = typeof SFX_IDS[number];
