import {z} from 'zod';
import {easingNameSchema, motionEffectSchema, type EasingName} from '../motion/primitives/schema';
import {kitSchema} from '../kit/schema';

export const trackSchema = (min: number, max: number) => z.array(z.object({frame: z.number().int().min(0).max(18000), value: z.number().min(min).max(max), ease: easingNameSchema.optional()}).strict()).min(1).max(240).refine(keys => keys.every((key, i) => !i || key.frame > keys[i - 1].frame), 'Track frames must strictly increase');
const point = z.object({x: z.number().finite(), y: z.number().finite()}).strict();
const mask = z.object({asset: z.string().min(1), mode: z.enum(['alpha', 'inverse-alpha']).default('alpha')}).strict();
const maskKeys = z.array(z.object({frame: z.number().int().nonnegative(), asset: z.string().min(1)}).strict()).min(2).max(40).refine(keys => keys.every((key, i) => !i || key.frame > keys[i - 1].frame), 'Mask frames must strictly increase');
export const flowSchema = z.discriminatedUnion('type', [z.object({type:z.literal('directional'),direction: z.enum(['up', 'down', 'left', 'right']), periodFrames: z.number().min(45).max(900), phase: z.number().min(0).max(1).default(0), opacity: z.number().min(0).max(.22), bandWidth: z.number().min(20).max(400), bounds: z.object({x: z.number(), y: z.number(), width: z.number().positive(), height: z.number().positive()}).strict(), }).strict(),z.object({type:z.literal('path'),opacity:z.number().min(0).max(.22),maskKeys}).strict()]);
/** Rendered footage (e.g. a Gaia Sky flight) as a numbered image sequence under assets/: `dir/prefix00000.jpg`...
 * The sequence plays one image per output frame from frame `start` (holding the first image before it and the last after). */
export const footageSchema = z.object({
  dir: z.string().regex(/^[a-zA-Z0-9][a-zA-Z0-9_/-]*$/, 'Footage dir must be a plain path relative to assets/').refine(v => !v.split('/').some(p => p === '..' || p === '.' || p === ''), 'Footage dir cannot traverse directories'),
  prefix: z.string().regex(/^[a-zA-Z0-9_-]*$/).default(''), digits: z.number().int().min(1).max(8).default(5),
  ext: z.enum(['jpg', 'png', 'webp']).default('jpg'), count: z.number().int().min(1).max(20000), start: z.number().int().min(0).max(18000).default(0),
}).strict();
export type FootageConfig = z.infer<typeof footageSchema>;
export const footageIndex = (f: FootageConfig, frame: number) => Math.max(0, Math.min(f.count - 1, Math.floor(frame) - f.start));
export const footageFile = (f: FootageConfig, frame: number) => `${f.dir}/${f.prefix ?? ''}${String(footageIndex(f, frame)).padStart(f.digits ?? 5, '0')}.${f.ext ?? 'jpg'}`;
export const footageFiles = (f: FootageConfig) => Array.from({length: f.count}, (_, i) => footageFile({...f, start: 0}, i));
/** A position over time: linear between keys, held before the first and after the last (tracked markers). */
export const pathSchema = z.array(z.object({frame: z.number().int().min(0).max(18000), x: z.number().finite(), y: z.number().finite()}).strict()).min(1).max(2400)
  .refine(keys => keys.every((key, i) => !i || key.frame > keys[i - 1].frame), 'Path frames must strictly increase');
export const pathAt = (path: Array<{frame: number; x: number; y: number}>, frame: number) => {
  if (frame <= path[0].frame) return {x: path[0].x, y: path[0].y};
  const i = path.findIndex(k => k.frame > frame);
  if (i < 0) return {x: path.at(-1)!.x, y: path.at(-1)!.y};
  const a = path[i - 1], b = path[i], t = (frame - a.frame) / (b.frame - a.frame);
  return {x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t};
};
/** Text that changes over time (counters): each key's text holds until the next key. */
export const textsSchema = z.array(z.object({frame: z.number().int().min(0).max(18000), text: z.string().min(1).max(60)}).strict()).min(1).max(2400)
  .refine(keys => keys.every((key, i) => !i || key.frame > keys[i - 1].frame), 'Text frames must strictly increase');
export const textAt = (texts: Array<{frame: number; text: string}>, frame: number) => {
  let text = texts[0].text;
  for (const k of texts) { if (k.frame <= frame) text = k.text; else break; }
  return text;
};
export const layerSchema = z.object({
  id: z.string().min(1),
  /** Omit for an effects-only layer (procedural smoke, strokes, particles) with no source image. */
  asset: z.string().min(1).optional(),
  /** Procedural themed vector element drawn in place of (or above) a source image. */
  kit: kitSchema.optional(),
  /** Rendered footage (image sequence) drawn full-group, in place of a source image. */
  footage: footageSchema.optional(),
  effects:z.array(motionEffectSchema).max(6).optional(),
  anchor: point.optional(),
  opacity: trackSchema(0, 1).optional(), x: trackSchema(-4000, 4000).optional(), y: trackSchema(-4000, 4000).optional(),
  /** Up to 12x: deep zooms into a large image (e.g. from the Sun out to the whole galaxy). */
  scale: trackSchema(.1, 12).optional(),
  /** Rotation in degrees around the layer anchor (tumbling props, floating figures). */
  rotate: trackSchema(-1440, 1440).optional(), brightness: trackSchema(.5, 1.5).optional(),
  /** Depth of field: blur in group pixels over time (rack focus). */
  blur: trackSchema(0, 60).optional(),
  /** Red shift (M4.4): 0 = natural colour, 1 = deep red, like light stretched by strong gravity. */
  tint: trackSchema(0, 1).optional(),
  /** How strongly the group's shots move this layer: 1 = with the camera, <1 = background (parallax), >1 = foreground. */
  depth: z.number().min(0).max(3).optional(),
  /** Screen-space layer (titles, readouts): ignores the group's shots. */
  screen: z.boolean().optional(),
  masks: z.array(mask).max(4).optional(),
  maskPadding: z.number().min(0).max(800).optional(),
  flow: flowSchema.optional(),
  pulse: z.object({periodFrames: z.number().min(30).max(900), brightness: z.number().min(0).max(.15).default(0), opacity: z.number().min(0).max(.15).default(0), phase: z.number().default(0)}).strict().optional(),
  textureDrift: z.object({x: z.number().min(-4).max(4), y: z.number().min(-4).max(4), periodFrames: z.number().min(30).max(900), opacity: z.number().min(0).max(.3)}).strict().optional(),
  reveal: z.discriminatedUnion('type', [
    z.object({type: z.literal('wipe'), direction: z.enum(['up', 'down', 'left', 'right']), bounds: z.object({x: z.number(), y: z.number(), width: z.number().positive(), height: z.number().positive()}).strict(), progress: trackSchema(0, 1), feather: z.number().min(0).max(60).optional(), invert: z.boolean().optional()}).strict(),
    z.object({type: z.literal('mask-sequence'), keys: z.array(z.object({frame: z.number().int().nonnegative(), asset: z.string().min(1)}).strict()).min(2).max(40).refine(keys => keys.every((key, i) => !i || key.frame > keys[i - 1].frame), 'Mask frames must strictly increase')}).strict(),
  ]).optional(),
}).strict().superRefine((layer, ctx) => {
  if (layer.asset && layer.kit) ctx.addIssue({code: 'custom', message: 'A layer uses either an asset or a kit element, not both'});
  if (layer.footage && (layer.asset || layer.kit)) ctx.addIssue({code: 'custom', message: 'A footage layer cannot also use an asset or a kit element'});
  if (layer.asset || layer.footage) return;
  const needsSource = [layer.textureDrift && 'textureDrift', layer.flow && 'flow', layer.effects?.some(e => e.clipToSource) && 'clipToSource'].filter(Boolean);
  if (needsSource.length) ctx.addIssue({code: 'custom', message: `Effects-only layer cannot use source-image features: ${needsSource.join(', ')}`});
  if (!layer.effects?.length && !layer.kit) ctx.addIssue({code: 'custom', message: 'A layer without an asset must declare a kit element or at least one effect'});
});
export const groupSchema = z.object({
  id: z.string().min(1), width: z.number().positive(), height: z.number().positive(), layers: z.array(layerSchema).min(1).max(40),
  /** Shots inside one scene (M4.1): zoom about a point in group pixels; `cut` jumps to the key instead of moving to it. */
  shots: z.array(z.object({frame: z.number().int().min(0).max(18000), zoom: z.number().min(.5).max(6), x: z.number(), y: z.number(), ease: easingNameSchema.optional(), cut: z.boolean().optional()}).strict())
    .min(1).max(40).refine(keys => keys.every((key, i) => !i || key.frame > keys[i - 1].frame), 'Shot frames must strictly increase').optional(),
  annotations: z.array(z.object({id: z.string().min(1), text: z.string().min(1).max(60), x: z.number(), y: z.number(), size: z.number().min(12).max(100).default(40), anchor: z.enum(['start', 'middle', 'end']).default('middle'), variant: z.enum(['plain', 'pill', 'ink', 'ring']).default('plain'), color: z.string().regex(/^#[0-9a-fA-F]{6}$/).optional(), pop: z.boolean().default(false), opacity: trackSchema(0, 1).optional(), connector: z.object({from: point, to: point}).strict().optional(),
    /** Follow a moving point (x/y become the first key's position); for ring markers on rendered footage. */
    path: pathSchema.optional(),
    /** Changing text (a counter); `text` is the fallback. */
    texts: textsSchema.optional(),
    /** Ring variant: circle radius around the point; the text sits beside it (offset dx, dy from the point). */
    ring: z.object({radius: z.number().min(4).max(400).default(38), dx: z.number().optional(), dy: z.number().optional(), width: z.number().min(1).max(20).default(4)}).strict().optional(),
    /** A row of `count` touching circles from the point to `to` (e.g. 30 Earths between Earth and the Moon); `progress` draws them in. */
    chain: z.object({to: pathSchema, count: z.number().int().min(2).max(80), progress: trackSchema(0, 1).optional(), fillOpacity: z.number().min(0).max(1).default(.18), labelOffset: z.number().default(60)}).strict().optional()}).strict()).max(12).optional(),
}).strict().refine(group => new Set(group.layers.map(layer => layer.id)).size === group.layers.length, 'Duplicate illustration layer ID').superRefine((group,ctx)=>{
 const effects=group.layers.flatMap(l=>l.effects??[]);
 if(new Set(effects.map(e=>e.id)).size!==effects.length)ctx.addIssue({code:'custom',message:'Motion effect IDs must be unique within a group'});
 if(effects.reduce((sum,e)=>sum+(e.type==='particles'?e.count:0),0)>240)ctx.addIssue({code:'custom',message:'Group particle budget exceeds 240 records'});
 if(effects.reduce((sum,e)=>sum+(e.type==='puffs'?e.count:0),0)>96)ctx.addIssue({code:'custom',message:'Group puff budget exceeds 96 records'});
});
export type IllustrationGroup = z.infer<typeof groupSchema>;
export type IllustrationLayerConfig = z.infer<typeof layerSchema>;
export type Track = Array<{frame: number; value: number; ease?: EasingName}>;
export type ShotKey = NonNullable<IllustrationGroup['shots']>[number];
export const layerAssetIds = (layer: IllustrationLayerConfig): string[] => [...(layer.asset ? [layer.asset] : []), ...(layer.masks?.map(item => item.asset) ?? []), ...(layer.reveal?.type === 'mask-sequence' ? layer.reveal.keys.map(key => key.asset) : []), ...(layer.flow?.type==='path'?layer.flow.maskKeys.map(key=>key.asset):[])];
