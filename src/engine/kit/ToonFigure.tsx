import React from 'react';
import type {Theme} from '../style/theme';
import {faceAt, isBlinking, laughPulse, laughShake, poseAt, skeleton, type FaceId, type Skeleton} from './figure';
import {nodAt, visemeAt, helmetOn, type FigureConfig} from './FigureElement';

/** Toon character renderer (M4.5): solid, cel-shaded bodies instead of sticks. Same skeleton and poses as the line figure,
 * so every animation tool keeps working. Limbs are tapered tubes drawn in three passes (ink outline, shadow, lit base) so
 * joints have no seams; the far arm and leg sit behind the torso in a darker tone; a rim light can catch the far edge.
 * Faces have big expressive eyes with lids and brows, which carry most of the acting. */
type Pt = {x: number; y: number};

/** A 0..1 value keyed over frames, smoothstepped between keys and held after the last. */
const keyed = (k: Array<{frame: number; value: number}> | undefined, frame: number) => {
  if (!k?.length || frame <= k[0].frame) return k?.[0]?.value ?? 0;
  for (let i = 1; i < k.length; i++) if (frame < k[i].frame) { const t = (frame - k[i - 1].frame) / (k[i].frame - k[i - 1].frame); return k[i - 1].value + (k[i].value - k[i - 1].value) * t * t * (3 - 2 * t); }
  return k[k.length - 1].value;
};

const hex = (h: string) => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
export const shade = (h: string, k: number) => '#' + hex(h).map(v => Math.max(0, Math.min(255, Math.round(k < 0 ? v * (1 + k) : v + (255 - v) * k))).toString(16).padStart(2, '0')).join('');

/** A capsule (rounded tube) from a (radius ra) to b (radius rb). */
export const capsule = (a: Pt, b: Pt, ra: number, rb: number) => {
  const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy) || 1e-3, nx = -dy / len, ny = dx / len;
  return `M ${a.x + nx * ra} ${a.y + ny * ra} L ${b.x + nx * rb} ${b.y + ny * rb} A ${rb} ${rb} 0 0 1 ${b.x - nx * rb} ${b.y - ny * rb} L ${a.x - nx * ra} ${a.y - ny * ra} A ${ra} ${ra} 0 0 1 ${a.x + nx * ra} ${a.y + ny * ra} Z`;
};

/** A tapered, puffy suit limb (M4.6). Each segment is a capsule, wider at its root; passes: ink outline, rim (lit edge),
 * shadow shifted away from the light (so the rim shows only on the lit side), lit base, highlight; then fold rings near
 * each joint so the sleeve reads as padded fabric. `light` is the unit direction the light comes from (local frame). */
const Limb: React.FC<{pts: Pt[]; r: number[]; color: string; ink: string; lw: number; light: Pt; rim?: string; folds?: number}> = ({pts, r, color, ink, lw, light, rim, folds = 2}) => {
  const segs = pts.slice(1).map((b, i) => ({a: pts[i], b, ra: r[i], rb: r[i + 1]}));
  // Each tapered segment is a quad between two circles (separate shapes, one fill), which avoids the arc-flag glitches a
  // single capsule path shows at some angles. Opacity goes on the group so overlaps don't darken.
  const pass = (fill: string, grow: number, shift: number, k: number, key: string, opacity = 1) => <g key={key} opacity={opacity}>{segs.map(({a, b, ra, rb}, i) => {
    const sh = (ra + rb) / 2 * shift, A = {x: a.x + light.x * sh, y: a.y + light.y * sh}, B = {x: b.x + light.x * sh, y: b.y + light.y * sh};
    const r0 = ra * k + grow, r1 = rb * k + grow, L = Math.hypot(B.x - A.x, B.y - A.y) || 1e-3, nx = -(B.y - A.y) / L, ny = (B.x - A.x) / L;
    return <g key={i}><circle cx={A.x} cy={A.y} r={r0} fill={fill}/><circle cx={B.x} cy={B.y} r={r1} fill={fill}/>
      <path d={`M ${A.x + nx * r0} ${A.y + ny * r0} L ${B.x + nx * r1} ${B.y + ny * r1} L ${B.x - nx * r1} ${B.y - ny * r1} L ${A.x - nx * r0} ${A.y - ny * r0} Z`} fill={fill}/></g>;
  })}</g>;
  const dark = shade(color, -.3);
  const fold = (a: Pt, b: Pt, t: number, rr: number, key: string) => {
    const L = Math.hypot(b.x - a.x, b.y - a.y) || 1, d = {x: (b.x - a.x) / L, y: (b.y - a.y) / L}, n = {x: -d.y, y: d.x};
    const c = {x: a.x + (b.x - a.x) * t, y: a.y + (b.y - a.y) * t}, w = rr * .82;
    return <path key={key} d={`M ${c.x - n.x * w} ${c.y - n.y * w} Q ${c.x + d.x * rr * .4} ${c.y + d.y * rr * .4} ${c.x + n.x * w} ${c.y + n.y * w}`} stroke={shade(color, -.3)} strokeWidth={lw * .6} fill="none" strokeLinecap="round"/>;
  };
  const rings: React.ReactElement[] = [];
  if (folds > 0 && segs.length >= 2) {
    const [s0, s1] = segs, mid = (t: number, sg: typeof s0) => sg.ra + (sg.rb - sg.ra) * t;
    [.7, .84].slice(0, folds).forEach((t, i) => rings.push(fold(s0.a, s0.b, t, mid(t, s0), `f0${i}`)));
    [.14, .28].slice(0, folds).forEach((t, i) => rings.push(fold(s1.a, s1.b, t, mid(t, s1), `f1${i}`)));
  }
  return <g>
    {pass(ink, lw, 0, 1, 'i')}
    {pass(rim ?? dark, 0, 0, 1, 'r')}
    {rim && pass(dark, 0, -.12, .96, 's')}
    {pass(color, 0, .14, .8, 'b')}
    {pass(shade(color, .45), 0, .52, .26, 'h', .7)}
    {rings}
  </g>;
};

const Eyes: React.FC<{s: Skeleton; face: FaceId; blink: boolean; ink: string; look: number; gaze: Pt; ha?: number; tears?: number; tear?: number}> = ({s, face, blink, ink, look, gaze, ha = 0, tears = 0, tear = 0}) => {
  const R = s.headR, cx = s.head.x + R * (.16 * look + .22 * gaze.x), cy = s.head.y - R * (.05 - .2 * gaze.y), gap = R * .39, rx = R * .245, ry = R * .32;
  const wide = face === 'shocked' || face === 'scared' || face === 'scream', pupil = wide ? R * .09 : R * .145;
  const lid: Record<string, [number, number]> = {neutral: [.12, .12], sad: [.25, .55], angry: [.6, .25], smug: [.55, .55], pain: [.5, .5], puffed: [.35, .35], tongue: [.3, .3]};
  const brow: Record<string, [number, number]> = {neutral: [0, 0], sad: [.35, -.15], angry: [-.45, .2], smug: [.1, -.25], shocked: [0, 0], scared: [.35, -.1], scream: [.2, 0], pain: [.3, -.2], happy: [0, 0], grin: [-.05, -.05], laugh: [.3, -.3]};
  const eye = (side: -1 | 1) => {
    const ex = cx + side * gap * .5 + (side < 0 ? -gap * .5 : gap * .5) * 0, x = cx + side * gap, inner = side * look > 0 ? 0 : 1;
    if (face === 'laugh') { // squeezed shut: a tight upturned arc that pinches harder on each "ha", cheek pushed up under it
      const sq = 1 + .25 * ha, yy = cy + ry * .15;
      return <g>
        <ellipse cx={x + side * rx * .15} cy={cy + ry * 1.05} rx={rx * 1.05} ry={ry * .42} fill="#ff8a9a" opacity=".45"/>
        <path d={`M ${x - rx * 1.1} ${yy + ry * .25 * sq} Q ${x} ${yy - ry * 1.1 * sq} ${x + rx * 1.1} ${yy + ry * .25 * sq}`} stroke={ink} strokeWidth={R * .1} fill="none" strokeLinecap="round"/>
        <path d={`M ${x + side * rx * 1.05} ${yy + ry * .2} l ${side * rx * .35} ${ry * .12}`} stroke={ink} strokeWidth={R * .05} strokeLinecap="round"/>
        {tears > .05 && <path d={`M ${x + side * rx * 1.15} ${yy + ry * .35} q ${side * rx * .28} ${ry * .55} 0 ${ry * .8} q ${-side * rx * .28} ${-ry * .25} 0 ${-ry * .8} Z`}
          transform={`translate(${side * rx * .1 * ha} ${ry * .5 * tears * ha})`} fill="#8fd8ff" stroke="#3a8fc4" strokeWidth={R * .025} opacity={Math.min(1, tears * 1.4)}/>}
      </g>;
    }
    if (blink || face === 'asleep') return <path d={`M ${x - rx} ${cy} Q ${x} ${cy + ry * .5} ${x + rx} ${cy}`} stroke={ink} strokeWidth={R * .07} fill="none" strokeLinecap="round"/>;
    if (face === 'happy' || face === 'grin') return <path d={`M ${x - rx} ${cy + ry * .2} Q ${x} ${cy - ry * .9} ${x + rx} ${cy + ry * .2}`} stroke={ink} strokeWidth={R * .08} fill="none" strokeLinecap="round"/>;
    if (face === 'dizzy') return <path d={`M ${x} ${cy} m ${-rx * .2} 0 a ${rx * .2} ${rx * .2} 0 1 1 ${rx * .4} 0 a ${rx * .45} ${rx * .45} 0 1 1 ${-rx * .9} 0 a ${rx * .7} ${rx * .7} 0 1 1 ${rx * 1.4} 0`} stroke={ink} strokeWidth={R * .05} fill="none"/>;
    if (face === 'pain') return <path d={`M ${x - rx} ${cy - ry * .5} L ${x + rx * .6 * side} ${cy} L ${x - rx} ${cy + ry * .5}`} transform={side < 0 ? `translate(${2 * x} 0) scale(-1 1)` : undefined} stroke={ink} strokeWidth={R * .07} fill="none" strokeLinecap="round" strokeLinejoin="round"/>;
    const lift = gaze.y < 0 ? 1 + gaze.y * .85 : 1, [lo0, li0] = lid[face] ?? [0, 0], lo = lo0 * lift, li = li0 * lift, lOuter = side * look > 0 ? lo : li, lInner = side * look > 0 ? li : lo;
    const px = x + look * rx * .3 * (1 - Math.abs(gaze.x)) + gaze.x * rx * .5, py = cy + ry * .1 + gaze.y * ry * .55;
    const top = cy - ry, lidL = top + ry * 2 * (side < 0 ? lOuter : lInner), lidR = top + ry * 2 * (side < 0 ? lInner : lOuter);
    void ex; void inner;
    return <g>
      <ellipse cx={x} cy={cy} rx={rx} ry={ry} fill="#ffffff" stroke={ink} strokeWidth={R * .055}/>
      <circle cx={px} cy={py} r={pupil} fill={ink}/>
      <circle cx={px + pupil * .35} cy={py - pupil * .4} r={pupil * .35} fill="#ffffff"/>
      {(lOuter > 0 || lInner > 0) && <path d={`M ${x - rx * 1.15} ${top - R * .05} L ${x + rx * 1.15} ${top - R * .05} L ${x + rx * 1.15} ${lidR} L ${x - rx * 1.15} ${lidL} Z`} fill={ink} opacity=".92"
        clipPath={undefined}/>}
    </g>;
  };
  const [bt, bi] = brow[face] ?? [0, 0];
  const browPath = (side: -1 | 1) => { const x = cx + side * gap, y = cy - ry * 1.45, outer = side * look > 0 ? 1 : -1;
    const yo = y - bt * R * .25 * (outer > 0 ? 1 : -1) * 0 - (side * look > 0 ? -bi : bt) * R * .3, yi = y - (side * look > 0 ? bt : -bi) * R * .3;
    return <path key={side} d={`M ${x - rx * 1.1} ${(side < 0 ? yo : yi) + R * .03} Q ${x} ${(yo + yi) / 2 - R * .07} ${x + rx * 1.1} ${(side < 0 ? yi : yo) + R * .03}`} stroke={ink} strokeWidth={R * .09} fill="none" strokeLinecap="round"/>; };
  // A single tear under the near eye: it wells at the lid, then runs a little way and hangs.
  const drop = tear > .02 && (() => { const x = cx + gap + rx * .55, y = cy + ry * (.8 + 1.1 * tear), r = R * .085 * Math.min(1, tear * 2);
    return <path d={`M ${x} ${y - r * 1.9} Q ${x + r * 1.05} ${y - r * .2} ${x} ${y + r} Q ${x - r * 1.05} ${y - r * .2} ${x} ${y - r * 1.9} Z`} fill="#8fd8ff" stroke="#3a8fc4" strokeWidth={R * .025}/>; })();
  return <g>{eye(-1)}{eye(1)}{browPath(-1)}{browPath(1)}{drop}</g>;
};

const Mouth: React.FC<{s: Skeleton; face: FaceId; ink: string; look: number; viseme: string | null; gaze: Pt; ha?: number}> = ({s, face, ink, look, viseme, gaze, ha = 0}) => {
  const R = s.headR, x = s.head.x + R * (.2 * look + .22 * gaze.x), y = s.head.y + R * (.47 + .18 * gaze.y), w = R * .33;
  if (viseme && viseme !== 'closed') { const o = viseme === 'round' ? .7 : viseme === 'small' ? .5 : 1; return <ellipse cx={x} cy={y} rx={w * .7 * o} ry={R * .13 * (viseme === 'round' ? 1.3 : o)} fill="#5a1d24" stroke={ink} strokeWidth={R * .04}/>; }
  switch (face) {
    case 'happy': return <path d={`M ${x - w} ${y - R * .05} Q ${x} ${y + R * .22} ${x + w} ${y - R * .05}`} stroke={ink} strokeWidth={R * .07} fill="none" strokeLinecap="round"/>;
    case 'grin': return <g><path d={`M ${x - w * 1.2} ${y - R * .08} Q ${x} ${y + R * .42} ${x + w * 1.2} ${y - R * .08} Z`} fill="#5a1d24" stroke={ink} strokeWidth={R * .05} strokeLinejoin="round"/><path d={`M ${x - w * .9} ${y - R * .04} L ${x + w * .9} ${y - R * .04}`} stroke="#ffffff" strokeWidth={R * .07}/><ellipse cx={x} cy={y + R * .16} rx={w * .45} ry={R * .06} fill="#e46a7a"/></g>;
    case 'laugh': { // wide open "HA": flat top lip with teeth, deep jaw that snaps open on each contraction
      const d = R * (.26 + .2 * ha), ww = w * (1.25 + .1 * ha), top = y - R * .1;
      return <g>
        <path d={`M ${x - ww} ${top} Q ${x} ${top - R * .06} ${x + ww} ${top} Q ${x + ww * .85} ${top + d} ${x} ${top + d} Q ${x - ww * .85} ${top + d} ${x - ww} ${top} Z`} fill="#5a1d24" stroke={ink} strokeWidth={R * .05} strokeLinejoin="round"/>
        <path d={`M ${x - ww * .8} ${top + R * .02} Q ${x} ${top - R * .03} ${x + ww * .8} ${top + R * .02} L ${x + ww * .72} ${top + R * .08} Q ${x} ${top + R * .04} ${x - ww * .72} ${top + R * .08} Z`} fill="#ffffff"/>
        <ellipse cx={x} cy={top + d * .78} rx={ww * .5} ry={d * .2} fill="#e46a7a"/>
      </g>;
    }
    case 'shocked': case 'scared': return <ellipse cx={x} cy={y + R * .04} rx={w * .45} ry={R * .15} fill="#5a1d24" stroke={ink} strokeWidth={R * .05}/>;
    case 'scream': return <g><path d={`M ${x - w} ${y - R * .1} Q ${x} ${y - R * .2} ${x + w} ${y - R * .1} Q ${x + w * .7} ${y + R * .45} ${x} ${y + R * .45} Q ${x - w * .7} ${y + R * .45} ${x - w} ${y - R * .1} Z`} fill="#5a1d24" stroke={ink} strokeWidth={R * .05}/><ellipse cx={x} cy={y + R * .32} rx={w * .4} ry={R * .07} fill="#e46a7a"/></g>;
    case 'sad': case 'pain': return <path d={`M ${x - w} ${y + R * .1} Q ${x} ${y - R * .12} ${x + w} ${y + R * .1}`} stroke={ink} strokeWidth={R * .07} fill="none" strokeLinecap="round"/>;
    case 'angry': return <path d={`M ${x - w} ${y + R * .06} L ${x + w} ${y + R * .02}`} stroke={ink} strokeWidth={R * .08} strokeLinecap="round"/>;
    case 'smug': return <path d={`M ${x - w} ${y + R * .02} Q ${x + w * .2} ${y + R * .08} ${x + w * 1.1} ${y - R * .12}`} stroke={ink} strokeWidth={R * .07} fill="none" strokeLinecap="round"/>;
    case 'dizzy': return <path d={`M ${x - w} ${y} q ${w * .25} ${-R * .1} ${w * .5} 0 t ${w * .5} 0 t ${w * .5} 0 t ${w * .5} 0`} stroke={ink} strokeWidth={R * .06} fill="none"/>;
    case 'tongue': return <g><path d={`M ${x - w} ${y} Q ${x} ${y + R * .15} ${x + w} ${y}`} stroke={ink} strokeWidth={R * .06} fill="none"/><path d={`M ${x - w * .3} ${y + R * .07} q ${w * .3} ${R * .3} ${w * .6} 0`} fill="#e46a7a" stroke={ink} strokeWidth={R * .04}/></g>;
    case 'puffed': return <ellipse cx={x} cy={y} rx={w * .5} ry={R * .06} fill={ink}/>;
    default: return <path d={`M ${x - w * .7} ${y + R * .02} Q ${x} ${y + R * .07} ${x + w * .7} ${y + R * .02}`} stroke={ink} strokeWidth={R * .07} fill="none" strokeLinecap="round"/>;
  }
};

export const ToonFigure: React.FC<{config: FigureConfig; theme: Theme; width: number; height: number; frame: number; id: string}> = ({config: c, theme, width, height, frame, id}) => {
  void theme;
  const laughI = keyed(c.laugh, frame), ha = laughI > 0 ? laughPulse(frame, c.seed) * laughI : 0;
  // Idle breathing: a slow chest rise and a little head drift, so a waiting figure never looks frozen.
  const breath = Math.sin(frame / 26 + c.seed * 1.7);
  const raw = laughShake(poseAt(c.poses, frame), laughI, frame, c.seed), nod = nodAt(c.talk, frame, c.nod ?? 4);
  const pose = {...raw, squash: raw.squash + .008 * breath, head: raw.head + 1.2 * breath + (nod ?? 0)};
  const h = c.height * height, build = c.build ?? {head: 1, torso: 1, arms: 1, legs: 1}, bulk = c.bulk ?? 1;
  // M4.6 proportions: the helmet a little smaller than before, a fuller torso, so they read as astronauts, not heads on sticks.
  const s = skeleton(pose, h, {head: build.head * 1.16, torso: build.torso * 1.0, arms: build.arms * .95, legs: build.legs * .9});
  const ink = c.ink ?? '#1b1f2e', lw = Math.max(2, h * .011), suit = c.suit ?? '#eef1f6', visor = c.visorTint ?? c.visor ?? '#9fd3ff', skin = c.skin ?? '#f2d3bd';
  const glove = c.glove ?? shade(suit, -.12), boot = c.boot ?? '#e9edf3', boxy = c.suitStyle === 'boxy', trim = c.stripe ?? shade(suit, -.25);
  const flip = c.facing === 'left' ? -1 : 1, centre = {x: s.hip.x, y: (s.hip.y + s.neck.y) / 2};
  const la = (c.lightAngle ?? -37) * Math.PI / 180, light = {x: Math.sin(la) * flip, y: -Math.cos(la)}, rim = c.rim;
  const face = faceAt(c.faces, frame), blink = c.blink && isBlinking(frame, c.seed), look = 1, astro = c.outfit === 'astronaut', helmet = astro && helmetOn(c.helmet, frame);
  const feats = c.features ?? [];
  const gaze = (() => { const k = c.gaze; if (!k?.length) return {x: 0, y: 0}; let g = k[k.length - 1];
    if (frame <= k[0].frame) g = k[0]; else for (let i = 1; i < k.length; i++) if (frame < k[i].frame) { const t = (frame - k[i - 1].frame) / (k[i].frame - k[i - 1].frame), e = t * t * (3 - 2 * t);
      g = {frame, x: k[i - 1].x + (k[i].x - k[i - 1].x) * e, y: k[i - 1].y + (k[i].y - k[i - 1].y) * e}; break; }
    return {x: g.x * flip, y: g.y}; })();
  const jitter = c.shiver ? Math.sin(frame * 2.7 + c.seed) * c.shiver : 0;
  const transform = `translate(${c.x * width + jitter} ${c.y * height}) scale(${flip} 1) rotate(${pose.rotate} ${centre.x} ${centre.y})`;
  // Torso frame: hip to neck.
  const ang = Math.atan2(s.neck.x - s.hip.x, s.hip.y - s.neck.y), ux = Math.sin(ang), uy = -Math.cos(ang), px = -uy, py = ux;
  const tLen = Math.hypot(s.neck.x - s.hip.x, s.neck.y - s.hip.y), tw = h * (boxy ? .14 : .128) * bulk;
  const T = (x: number, y: number) => ({x: s.hip.x + px * x + ux * y, y: s.hip.y + py * x + uy * y});
  const sh = (side: number) => T(tw * .78 * side, tLen * .9), hp = (side: number) => T(tw * .48 * side, -tw * .05);
  const off = (p: Pt, d: Pt) => ({x: p.x + d.x - s.shoulder.x, y: p.y + d.y - s.shoulder.y});
  const offH = (p: Pt, d: Pt) => ({x: p.x + d.x - s.hip.x, y: p.y + d.y - s.hip.y});
  // The far shoulder sits at the body's edge so the far arm hangs outside the torso (a round build like Pip's hid it).
  const shF = sh(1), shB = T(-tw * .98, tLen * .88), hF = hp(1), hB = hp(-1);
  const armR = [shF, off(s.elbowR, shF), off(s.handR, shF)], armL = [shB, off(s.elbowL, shB), off(s.handL, shB)];
  const legR0 = [hF, offH(s.kneeR, hF), offH(s.footR, hF)], legL0 = [hB, offH(s.kneeL, hB), offH(s.footL, hB)];
  // The trouser leg stops inside the boot shaft (so no joint circle shows under the sole); boots still use the real foot.
  const shin = (L: Pt[]) => [L[0], L[1], {x: L[1].x + (L[2].x - L[1].x) * .72, y: L[1].y + (L[2].y - L[1].y) * .72}];
  const legR = shin(legR0), legL = shin(legL0);
  const lb = Math.sqrt(bulk), aR = [h * .062 * lb, h * .056 * lb, h * .047 * lb], lR = [h * .078 * lb, h * .07 * lb, h * .06 * lb];
  const far = shade(suit, -.2);
  // Barrel torso (y up the spine): hips, a slight waist, a full chest, rounded shoulders.
  const torsoPath = (k: number, dx = 0, dy = 0) => {
    const P = (x: number, y: number) => { const q = T(x * k + dx, y + dy); return `${q.x} ${q.y}`; };
    const W = boxy ? 1.12 : 1;
    return `M ${P(-tw * .95, -tw * .06)} C ${P(-tw * .98 * W, tLen * .35)} ${P(-tw * 1.12 * W, tLen * .62)} ${P(-tw * 1.02 * W, tLen * .92)} Q ${P(-tw * .78, tLen * 1.12)} ${P(0, tLen * 1.12)} Q ${P(tw * .78, tLen * 1.12)} ${P(tw * 1.02 * W, tLen * .92)} C ${P(tw * 1.12 * W, tLen * .62)} ${P(tw * .98 * W, tLen * .35)} ${P(tw * .95, -tw * .06)} Q ${P(0, -tw * .42)} ${P(-tw * .95, -tw * .06)} Z`;
  };
  const lightLocal = {x: light.x * px + light.y * py, y: light.x * ux + light.y * uy};
  /** Moon boot in the shin's frame (y down the shin): a padded shaft over the lower leg, a rounded toe, a thick ridged sole. */
  const boots = (pts: Pt[], color: string, key: string) => { const k = pts[1], f = pts[2], a = Math.atan2(f.y - k.y, f.x - k.x) - Math.PI / 2, bw = h * .1 * lb, bh = h * .058;
    const body = `M ${-bw * .5} ${-bh * 1.15} L ${bw * .46} ${-bh * 1.15} L ${bw * .52} ${-bh * .2} Q ${bw * 1.18} ${-bh * .14} ${bw * 1.12} ${bh * .45} L ${bw * 1.12} ${bh * .6} L ${-bw * .62} ${bh * .6} L ${-bw * .62} ${bh * .3} Q ${-bw * .66} ${-bh * .3} ${-bw * .5} ${-bh * 1.15} Z`;
    const lL = {x: light.x * Math.cos(-a) - light.y * Math.sin(-a), y: light.x * Math.sin(-a) + light.y * Math.cos(-a)};
    return <g key={key} transform={`translate(${f.x} ${f.y}) rotate(${a * 180 / Math.PI})`}>
      <path d={body} fill={ink} stroke={ink} strokeWidth={lw * 2} strokeLinejoin="round"/>
      <path d={body} fill={rim ?? shade(color, -.28)}/>
      <path d={body} fill={shade(color, -.28)} transform={`translate(${-lL.x * bw * .08} ${-lL.y * bh * .12})`}/>
      <path d={body} fill={color} transform={`translate(${lL.x * bw * .1} ${lL.y * bh * .1}) scale(.86)`}/>
      <rect x={-bw * .56} y={-bh * 1.15} width={bw * 1.06} height={bh * .32} rx={bh * .1} fill={trim} stroke={ink} strokeWidth={lw * .8}/>
      <rect x={-bw * .66} y={bh * .3} width={bw * 1.82} height={bh * .34} rx={bh * .1} fill={shade(color, -.45)} stroke={ink} strokeWidth={lw * .8}/>
      {[0, 1, 2, 3].map(i => <path key={i} d={`M ${-bw * .4 + i * bw * .42} ${bh * .34} l 0 ${bh * .26}`} stroke={shade(color, -.6)} strokeWidth={lw * .7}/>)}
    </g>; };
  /** Glove in the forearm's frame (x along the forearm): a padded cuff, a mitten with a thumb, a knuckle seam. */
  const gloves = (pts: Pt[], color: string, key: string) => { const e = pts[1], hd = pts[2], a = Math.atan2(hd.y - e.y, hd.x - e.x), r = h * .052 * lb;
    const cuff = <rect x={-r * .75} y={-r * .78} width={r * .62} height={r * 1.56} rx={r * .22} fill={trim} stroke={ink} strokeWidth={lw}/>;
    return <g key={key} transform={`translate(${hd.x} ${hd.y}) rotate(${a * 180 / Math.PI})`}>
      <path d={capsule({x: r * .2, y: -r * .4}, {x: r * .62, y: -r * .98}, r * .27, r * .24)} fill={shade(color, -.1)} stroke={ink} strokeWidth={lw}/>
      <ellipse cx={r * .5} cy={r * .05} rx={r * .82} ry={r * .72} fill={color} stroke={ink} strokeWidth={lw}/>
      <ellipse cx={r * .45} cy={r * .32} rx={r * .55} ry={r * .3} fill={shade(color, -.22)} opacity=".55"/>
      <path d={`M ${r * .95} ${-r * .3} Q ${r * 1.15} ${r * .05} ${r * .95} ${r * .42}`} stroke={shade(color, -.35)} strokeWidth={lw * .7} fill="none"/>
      {cuff}
    </g>; };
  // Backpack (life-support pack) behind the shoulders, its top showing above the far shoulder.
  const pack = astro && (() => { const c0 = T(-tw * .95, tLen * .62), pw = tw * 1.0, ph = tLen * 1.0;
    return <g transform={`translate(${c0.x} ${c0.y}) rotate(${ang * 180 / Math.PI})`}>
      <rect x={-pw / 2} y={-ph / 2} width={pw} height={ph} rx={tw * .22} fill={shade(suit, -.24)} stroke={ink} strokeWidth={lw * 1.2}/>
      <rect x={-pw / 2 + tw * .08} y={-ph / 2 + tw * .08} width={pw - tw * .16} height={ph * .2} rx={tw * .12} fill={shade(suit, -.1)}/>
      <path d={`M ${-pw * .3} ${ph * .15} L ${pw * .3} ${ph * .15} M ${-pw * .3} ${ph * .27} L ${pw * .3} ${ph * .27}`} stroke={shade(suit, -.4)} strokeWidth={lw * .8}/>
    </g>; })();
  const neckRing = T(0, tLen * 1.04);
  const thrust = keyed(c.thrust, frame), shadowAmt = keyed(c.shadow, frame);
  const plume = astro && thrust > .02 && (() => {
    const out: React.ReactElement[] = [];
    [-1.25, -.75].forEach((xo, j) => {
      const n0 = T(tw * xo, tLen * .14), dir = {x: -ux, y: -uy}, side = {x: px, y: py};
      const L = h * .42 * thrust * (.82 + .18 * Math.sin(frame * 2.3 + j * 1.7)), wd = h * .05 * (.6 + .4 * thrust);
      const cone = (len: number, wid: number, fill: string, op: number, k: string) => { const t2 = {x: n0.x + dir.x * len, y: n0.y + dir.y * len};
        out.push(<path key={k} d={`M ${n0.x + side.x * wid * .5} ${n0.y + side.y * wid * .5} Q ${t2.x + side.x * wid} ${t2.y + side.y * wid} ${t2.x} ${t2.y} Q ${t2.x - side.x * wid} ${t2.y - side.y * wid} ${n0.x - side.x * wid * .5} ${n0.y - side.y * wid * .5} Z`} fill={fill} opacity={op}/>); };
      cone(L, wd * 1.6, '#9fdcff', .35, `o${j}`); cone(L * .75, wd, '#dff4ff', .7, `m${j}`); cone(L * .4, wd * .5, '#ffffff', .95, `c${j}`);
      for (let q = 0; q < 6; q++) { const ph = ((frame * .09 + q / 6 + j * .37) % 1), d = L * (.4 + ph * .9), jit = Math.sin(q * 12.9 + j) * wd * .8 * ph;
        out.push(<circle key={`p${j}${q}`} cx={n0.x + dir.x * d + side.x * jit} cy={n0.y + dir.y * d + side.y * jit} r={wd * (.35 + ph * .9)} fill="#e8f6ff" opacity={(1 - ph) * .55 * thrust}/>); }
      out.push(<rect key={`n${j}`} x={n0.x - wd * .45} y={n0.y - wd * .3} width={wd * .9} height={wd * .6} rx={wd * .15} fill="#5b6478" stroke={ink} strokeWidth={lw * .7} transform={`rotate(${ang * 180 / Math.PI} ${n0.x} ${n0.y})`}/>);
    });
    return <g>{out}</g>;
  })();
  const pad = (p: Pt, color: string, key: string, withPatch = false) => { const rx = h * .068 * lb, ry = h * .05 * lb;
    return <g key={key} transform={`translate(${p.x} ${p.y}) rotate(${ang * 180 / Math.PI})`}>
      <ellipse cx={0} cy={-ry * .1} rx={rx} ry={ry} fill={color} stroke={ink} strokeWidth={lw}/>
      <ellipse cx={-lightLocal.x * rx * -.25} cy={-ry * .35} rx={rx * .55} ry={ry * .35} fill={shade(color, .4)} opacity=".6"/>
      {withPatch && c.patch && <g transform={`scale(${flip} 1)`}>
        <circle cx={0} cy={ry * .05} r={ry * .62} fill={c.patch.color} stroke={ink} strokeWidth={lw * .8}/>
        <text x={0} y={ry * .05} dy=".36em" textAnchor="middle" fontFamily="Arial Rounded MT Bold, Arial, sans-serif" fontWeight={900} fontSize={ry * .78} fill="#ffffff" stroke={ink} strokeWidth={lw * .35} paintOrder="stroke">{c.patch.text}</text>
      </g>}
    </g>; };
  const R = s.headR, HR = R * 1.3, la2 = Math.atan2(light.x, -light.y);
  const arcAt = (r: number, a0: number, a1: number) => { const p = (a: number) => `${s.head.x + Math.sin(a) * r} ${s.head.y - Math.cos(a) * r}`; return `M ${p(a0)} A ${r} ${r} 0 0 1 ${p(a1)}`; };
  const hair = '#4a2c22';
  return <g transform={transform}>
    {shadowAmt > .01 && <ellipse cx={s.hip.x} cy={h * .012} rx={h * .2 * bulk} ry={h * .028} fill="#000000" opacity={.32 * shadowAmt}/>}
    {/* the pack sits on the back; the far limbs hang in front of it, behind the body, a step darker */}
    {plume}
    {pack}
    <Limb pts={legL} r={lR} color={far} ink={ink} lw={lw} light={light} rim={rim}/>
    {boots(legL0, shade(boot, -.15), 'bl')}
    <Limb pts={armL} r={aR} color={far} ink={ink} lw={lw} light={light} rim={rim}/>
    {gloves(armL, shade(glove, -.15), 'gl')}
    {astro && pad(shB, shade(suit, -.15), 'pb')}
    {/* near leg: in front of the far one, its hip tucked under the torso's hem */}
    <Limb pts={legR} r={lR} color={suit} ink={ink} lw={lw} light={light} rim={rim}/>
    {boots(legR0, boot, 'br')}
    {/* torso: outline, rim, shadow, lit base, highlight, details */}
    <path d={torsoPath(1)} fill={ink} stroke={ink} strokeWidth={lw * 2} strokeLinejoin="round"/>
    <path d={torsoPath(1)} fill={rim ?? shade(suit, -.3)}/>
    {rim && <path d={torsoPath(.97, -lightLocal.x * tw * .1, -lightLocal.y * tw * .1)} fill={shade(suit, -.3)}/>}
    <path d={torsoPath(.8, lightLocal.x * tw * .2, lightLocal.y * tw * .1)} fill={suit}/>
    <path d={torsoPath(.3, lightLocal.x * tw * .5, lightLocal.y * tw * .2)} fill={shade(suit, .45)} opacity=".6"/>
    {c.stripe && (() => { const a = T(-tw * 1.02, tLen * .5), b = T(tw * 1.02, tLen * .5); return <path d={`M ${a.x} ${a.y} L ${b.x} ${b.y}`} stroke={c.stripe} strokeWidth={tLen * .09}/>; })()}
    {astro && (() => { const p0 = T(tw * .05, tLen * .7); return <g transform={`translate(${p0.x} ${p0.y}) rotate(${ang * 180 / Math.PI})`}>
      <rect x={-tw * .46} y={-tLen * .14} width={tw * .92} height={tLen * .28} rx={tw * .1} fill="#d7dde8" stroke={ink} strokeWidth={lw}/>
      <circle cx={-tw * .2} cy={0} r={tw * .09} fill="#e3504a"/><circle cx={tw * .02} cy={0} r={tw * (.09 + .05 * thrust)} fill={thrust > .02 ? '#b8ffcf' : '#5ed08a'}/><rect x={tw * .15} y={-tLen * .06} width={tw * .2} height={tLen * .12} rx={tw * .03} fill="#4a8ff0"/>
    </g>; })()}
    {(() => { const a = T(-tw * .92, tw * .02), b = T(tw * .92, tw * .02); return <path d={`M ${a.x} ${a.y} L ${b.x} ${b.y}`} stroke={shade(suit, -.38)} strokeWidth={tw * .24} strokeLinecap="round"/>; })()}
    {/* head: neck ring, hair, face, helmet glass */}
    {astro && <ellipse cx={neckRing.x} cy={neckRing.y} rx={R * 1.05} ry={R * .36} fill={trim} stroke={ink} strokeWidth={lw * 1.2}/>}
    {feats.includes('ponytail') && <g>
      <ellipse cx={s.head.x - R * .95} cy={s.head.y + R * .15} rx={R * .32} ry={R * .5} fill={hair} stroke={ink} strokeWidth={lw} transform={`rotate(-18 ${s.head.x - R * .95} ${s.head.y + R * .15})`}/>
    </g>}
    <circle cx={s.head.x} cy={s.head.y} r={R} fill={skin} stroke={ink} strokeWidth={lw * 1.4}/>
    <circle cx={s.head.x - light.x * R * .25} cy={s.head.y - light.y * R * .25} r={R * .8} fill={shade(skin, -.14)} opacity=".3"/>
    {feats.includes('ponytail') && <path d={`M ${s.head.x - R * .98} ${s.head.y + R * .05} Q ${s.head.x - R * 1.0} ${s.head.y - R * 1.05} ${s.head.x + R * .1} ${s.head.y - R * 1.0} Q ${s.head.x + R * .85} ${s.head.y - R * .9} ${s.head.x + R * .92} ${s.head.y - R * .35} Q ${s.head.x + R * .3} ${s.head.y - R * .62} ${s.head.x - R * .4} ${s.head.y - R * .5} Q ${s.head.x - R * .78} ${s.head.y - R * .3} ${s.head.x - R * .98} ${s.head.y + R * .05} Z`} fill={hair} stroke={ink} strokeWidth={lw}/>}
    <g transform={flip < 0 ? `translate(${2 * s.head.x} 0) scale(-1 1)` : undefined}>
      <Eyes s={s} face={face} blink={blink} ink={ink} look={look} gaze={gaze} ha={ha} tears={Math.max(0, laughI - .6) / .4} tear={keyed(c.tear, frame)}/>
      <Mouth s={s} face={face} ink={ink} look={look} viseme={visemeAt(c.talk, frame)} gaze={gaze} ha={ha}/>
      <g transform={`translate(${gaze.x * R * .22} ${gaze.y * R * .18})`}>
      {feats.includes('mustache') && <path d={`M ${s.head.x + R * .2 - R * .4} ${s.head.y + R * .38} Q ${s.head.x + R * .2} ${s.head.y + R * .18} ${s.head.x + R * .6} ${s.head.y + R * .38} Q ${s.head.x + R * .2} ${s.head.y + R * .31} ${s.head.x + R * .2 - R * .4} ${s.head.y + R * .38} Z`} fill="#3a2a22" stroke={ink} strokeWidth={lw * .6}/>}
      {feats.includes('glasses') && [-1, 1].map(k => <circle key={k} cx={s.head.x + R * .16 + k * R * .39} cy={s.head.y - R * .05} r={R * .32} fill="none" stroke={ink} strokeWidth={lw * 1.1}/>)}
      </g>
    </g>
    {helmet && <g>
      {feats.includes('antenna') && (() => { const a0 = {x: s.head.x - HR * .45, y: s.head.y - HR * .88}, tip = {x: a0.x - HR * .18, y: a0.y - HR * .55};
        return <g><path d={`M ${a0.x} ${a0.y} L ${tip.x} ${tip.y}`} stroke={ink} strokeWidth={lw * 1.2} strokeLinecap="round"/>
          <circle cx={tip.x} cy={tip.y} r={HR * .09} fill={Math.floor(frame / 15) % 2 ? '#ff5a4f' : '#ffb0a8'} stroke={ink} strokeWidth={lw * .8}/></g>; })()}
      <circle cx={s.head.x} cy={s.head.y} r={HR} fill={visor} fillOpacity=".18" stroke={ink} strokeWidth={lw * 1.5}/>
      {rim && <path d={arcAt(HR - lw * 1.4, la2 - 1.0, la2 + 1.0)} fill="none" stroke={rim} strokeWidth={R * .1} strokeLinecap="round" opacity=".85"/>}
      <path d={arcAt(HR * .86, -1.25, -.25)} fill="none" stroke="#ffffff" strokeWidth={R * .13} strokeLinecap="round" opacity=".85"/>
      <circle cx={s.head.x + HR * .62} cy={s.head.y - HR * .55} r={R * .07} fill="#ffffff" opacity=".9"/>
      {feats.includes('lamp') && <g><rect x={s.head.x + HR * .72} y={s.head.y - HR * .62} width={HR * .3} height={HR * .2} rx={HR * .05} fill="#d7dde8" stroke={ink} strokeWidth={lw}/>
        <circle cx={s.head.x + HR * 1.0} cy={s.head.y - HR * .52} r={HR * .07} fill="#fff6c2"/></g>}
    </g>}
    {/* a far hand that reaches across the front of the body (hands clasped, holding the belly) is drawn over the chest */}
    {(() => { const tx = (p: Pt) => (p.x - s.hip.x) * px + (p.y - s.hip.y) * py, across = tx(armL[2]) - tx(shB) > tw * .7;
      return across && <g><Limb pts={[armL[1], armL[2]]} r={[aR[1], aR[2]]} color={far} ink={ink} lw={lw} light={light} rim={rim} folds={0}/>{gloves(armL, shade(glove, -.15), 'gl2')}</g>; })()}
    {/* near arm last: over the torso and helmet collar, with its shoulder pad */}
    <Limb pts={armR} r={aR} color={suit} ink={ink} lw={lw} light={light} rim={rim}/>
    {gloves(armR, glove, 'gr')}
    {astro && pad(shF, suit, 'pf', true)}
    <title>{id}</title>
  </g>;
};
