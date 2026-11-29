import React from 'react';
import {seededRandom} from '../../motion/particles';
import type {Theme} from '../style/theme';
import type {KitConfig} from './schema';

/** Comedy props (M4.4): food, tools and cartoon marks for character gags. Motion comes from the layer tracks (x, y, rotate,
 * scale); `level` drives each item's own change (flakes spreading, milk ball shrinking, splat growing). */
type GagConfig = Extract<KitConfig, {type: 'gag'}>;

const levelAt = (keys: GagConfig['level'], frame: number) => {
  if (frame <= keys[0].frame) return keys[0].value;
  for (let i = 1; i < keys.length; i++) if (frame < keys[i].frame) {
    const a = keys[i - 1], b = keys[i], t = (frame - a.frame) / (b.frame - a.frame);
    return a.value + (b.value - a.value) * (t * t * (3 - 2 * t));
  }
  return keys[keys.length - 1].value;
};

/** A wobbling closed blob: radius r, wobble 0-1. Used for floating liquid. */
const wobblePath = (r: number, frame: number, wobble: number, seed: number) => {
  const pts = 14, ph = seed * 1.7;
  const p = Array.from({length: pts}, (_, i) => {
    const a = i / pts * Math.PI * 2, k = 1 + wobble * (.07 * Math.sin(a * 2 + frame * .21 + ph) + .045 * Math.sin(a * 3 - frame * .17 + ph * 2));
    return [Math.cos(a) * r * k, Math.sin(a) * r * k];
  });
  let d = '';
  for (let i = 0; i < pts; i++) {
    const [x0, y0] = p[i], [x1, y1] = p[(i + 1) % pts], mx = (x0 + x1) / 2, my = (y0 + y1) / 2;
    d += i ? ` Q ${x0} ${y0} ${mx} ${my}` : `M ${mx} ${my}`;
  }
  const [x0, y0] = p[0], [x1, y1] = p[1];
  return d + ` Q ${x0} ${y0} ${(x0 + x1) / 2} ${(y0 + y1) / 2} Z`;
};

export const Gag: React.FC<{config: GagConfig; theme: Theme; width: number; height: number; frame: number}> = ({config: c, theme, width, height, frame}) => {
  const s = c.size * Math.min(width, height), ink = c.ink ?? theme.line.color, w = Math.max(3, s * .04), font = theme.label.fontFamily;
  const at = `translate(${c.x * width} ${c.y * height}) rotate(${c.rotation})`, lv = levelAt(c.level, frame);
  switch (c.item) {
    case 'cereal-box': {
      // A tall cereal box with a made-up brand (text) and the rival's mustached face as the mascot.
      const bw = s * .62, bh = s, col = c.color ?? '#f0a531';
      return <g transform={at}>
        <path d={`M ${-bw / 2} ${-bh / 2} L ${bw / 2} ${-bh / 2} L ${bw / 2 + s * .1} ${-bh / 2 - s * .07} L ${-bw / 2 + s * .1} ${-bh / 2 - s * .07} Z`} fill="#d4851d" stroke={ink} strokeWidth={w}/>
        <path d={`M ${bw / 2} ${-bh / 2} L ${bw / 2 + s * .1} ${-bh / 2 - s * .07} L ${bw / 2 + s * .1} ${bh / 2 - s * .07} L ${bw / 2} ${bh / 2} Z`} fill="#c06f12" stroke={ink} strokeWidth={w}/>
        <rect x={-bw / 2} y={-bh / 2} width={bw} height={bh} fill={col} stroke={ink} strokeWidth={w}/>
        <rect x={-bw / 2} y={-bh * .38} width={bw} height={bh * .2} fill="#d6453b"/>
        <text x={0} y={-bh * .24} textAnchor="middle" fontFamily={font} fontWeight={700} fontSize={s * .14} fill="#ffffff" stroke={ink} strokeWidth={s * .012} paintOrder="stroke">{c.text ?? 'ROOK-O\'s'}</text>
        {/* mascot: square helmet, brows, mustache, thumbs up */}
        <rect x={-s * .14} y={-bh * .1} width={s * .28} height={s * .27} rx={s * .07} fill="#ffffff" stroke={ink} strokeWidth={w * .8}/>
        <circle cx={0} cy={bh * .03} r={s * .1} fill="#f1d3b8" stroke={ink} strokeWidth={w * .6}/>
        <path d={`M ${-s * .07} ${-bh * .005} l ${s * .05} ${s * .012} M ${s * .07} ${-bh * .005} l ${-s * .05} ${s * .012}`} stroke={ink} strokeWidth={w * .9} strokeLinecap="round"/>
        <path d={`M ${-s * .06} ${bh * .07} Q 0 ${bh * .03} ${s * .06} ${bh * .07}`} stroke={ink} strokeWidth={w * 1.1} fill="none" strokeLinecap="round"/>
        {[[-.18, .3], [.05, .36], [.2, .26], [-.05, .24], [-.2, .42], [.17, .42]].map(([x, y], i) => <circle key={i} cx={bw * x} cy={bh * y} r={s * .035} fill="none" stroke="#7a3f0c" strokeWidth={w * .9}/>)}
      </g>;
    }
    case 'bowl': {
      const r = s * .5, col = c.color ?? '#5ec8ff';
      return <g transform={at}>
        <path d={`M ${-r} ${-r * .1} Q ${-r * .9} ${r * .65} 0 ${r * .62} Q ${r * .9} ${r * .65} ${r} ${-r * .1} Z`} fill={col} stroke={ink} strokeWidth={w}/>
        <ellipse cx={0} cy={-r * .1} rx={r} ry={r * .2} fill="#2a3450" stroke={ink} strokeWidth={w}/>
        {lv > .05 && Array.from({length: Math.round(lv * 8)}, (_, i) => <circle key={i} cx={(i - 3.5) * r * .2} cy={-r * .12 + (i % 2) * r * .05} r={r * .08} fill="#e8b04a" stroke={ink} strokeWidth={w * .5}/>)}
        <path d={`M ${-r * .7} ${r * .15} Q ${-r * .55} ${r * .4} ${-r * .25} ${r * .45}`} stroke="#ffffff" strokeWidth={w * 1.1} fill="none" opacity=".6" strokeLinecap="round"/>
      </g>;
    }
    case 'flakes': {
      // Cereal rings drifting apart and tumbling; level = spread (0 packed in a clump, 1 spread over `size`).
      const random = seededRandom(c.seed);
      return <g transform={at}>{Array.from({length: c.count}, (_, i) => {
        const a = random() * Math.PI * 2, d = (.15 + random() * .85) * s * .5 * lv, r = s * (.022 + random() * .012), spin = (random() - .5) * 6;
        const x = Math.cos(a) * d + Math.sin(frame * .03 + i) * s * .01 * lv, y = Math.sin(a) * d * .8 + Math.cos(frame * .025 + i) * s * .01 * lv;
        return <g key={i} transform={`translate(${x} ${y}) rotate(${frame * spin})`}>
          <ellipse rx={r} ry={r * .8} fill="#e8b04a" stroke={ink} strokeWidth={Math.max(1.5, w * .45)}/>
          <ellipse rx={r * .35} ry={r * .28} fill="#7a3f0c"/>
        </g>;
      })}</g>;
    }
    case 'milk-ball': {
      // Floating milk held together by surface tension: it wobbles; level = how much is left (1 full, 0 gone).
      if (lv <= .01) return null;
      const r = s * .5 * Math.cbrt(lv);
      return <g transform={at}>
        <path d={wobblePath(r, frame, 1, c.seed)} fill={c.color ?? '#fbfbf6'} stroke={ink} strokeWidth={w}/>
        <path d={wobblePath(r * .78, frame + 9, .7, c.seed + 2)} transform={`translate(${r * .08} ${r * .1})`} fill="#e7ecf2" opacity=".7"/>
        <ellipse cx={-r * .35} cy={-r * .38} rx={r * .2} ry={r * .12} transform={`rotate(-35 ${-r * .35} ${-r * .38})`} fill="#ffffff"/>
      </g>;
    }
    case 'milk-pouch': return <g transform={at}>
      <path d={`M ${-s * .3} ${-s * .4} L ${s * .3} ${-s * .4} L ${s * .34} ${s * .4} Q 0 ${s * .5} ${-s * .34} ${s * .4} Z`} fill="#ffffff" stroke={ink} strokeWidth={w}/>
      <rect x={-s * .08} y={-s * .58} width={s * .16} height={s * .2} fill="#5ec8ff" stroke={ink} strokeWidth={w * .8}/>
      <text x={0} y={s * .12} textAnchor="middle" fontFamily={font} fontWeight={700} fontSize={s * .2} fill="#2a6fc4">MILK</text>
    </g>;
    case 'straw': {
      const L = s, sw = s * .07;
      return <g transform={at}>
        <path d={`M 0 0 L ${L * .78} 0 L ${L} ${-L * .16}`} stroke={ink} strokeWidth={sw + w * 1.4} fill="none" strokeLinecap="round" strokeLinejoin="round"/>
        <path d={`M 0 0 L ${L * .78} 0 L ${L} ${-L * .16}`} stroke="#ffffff" strokeWidth={sw} fill="none" strokeLinecap="round" strokeLinejoin="round"/>
        {[.1, .3, .5, .7].map(t => <path key={t} d={`M ${L * t} ${-sw / 2} l ${L * .06} ${sw}`} stroke={c.color ?? '#d6453b'} strokeWidth={sw * .45}/>)}
      </g>;
    }
    case 'wrench': {
      const L = s, jaw = s * .2, col = c.color ?? '#aeb8c8';
      return <g transform={at}>
        <rect x={-L * .42} y={-s * .06} width={L * .78} height={s * .12} rx={s * .06} fill={col} stroke={ink} strokeWidth={w}/>
        <path d={`M ${L * .3} ${-jaw} A ${jaw} ${jaw} 0 1 1 ${L * .3} ${jaw} L ${L * .42} ${s * .07} L ${L * .55} ${s * .07} L ${L * .55} ${-s * .07} L ${L * .42} ${-s * .07} Z`} fill={col} stroke={ink} strokeWidth={w}/>
        <circle cx={-L * .42} cy={0} r={s * .1} fill={col} stroke={ink} strokeWidth={w}/>
        <circle cx={-L * .42} cy={0} r={s * .04} fill={ink}/>
      </g>;
    }
    case 'bubble': {
      // Speech bubble that grows to fit its text; size = font size as a fraction of the short side. tail: where the speaker is.
      const text = c.text ?? '...', fs = s, bw = Math.max(fs * 2.2, text.length * fs * .52 + fs * 1.2), bh = fs * 1.9, r = bh * .45;
      const tx = c.tail === 'left' ? -bw * .28 : c.tail === 'right' ? bw * .28 : 0;
      const tail = c.tail === 'none' ? '' : ` M ${tx - fs * .35} ${bh / 2 - w} L ${tx + (c.tail === 'right' ? fs * .7 : -fs * .7)} ${bh / 2 + fs * .8} L ${tx + fs * .35} ${bh / 2 - w}`;
      return <g transform={at}>
        <rect x={-bw / 2} y={-bh / 2} width={bw} height={bh} rx={r} fill="#ffffff" stroke={ink} strokeWidth={w * 1.2}/>
        {tail && <path d={tail} fill="#ffffff" stroke={ink} strokeWidth={w * 1.2} strokeLinejoin="round"/>}
        {tail && <rect x={tx - fs * .45} y={bh / 2 - w * 2.6} width={fs * .9} height={w * 2.2} fill="#ffffff"/>}
        <text x={0} y={fs * .34} textAnchor="middle" fontFamily={font} fontWeight={700} fontSize={fs} fill={c.color ?? ink}>{text}</text>
      </g>;
    }
    case 'dizzy': {
      // Stars circling a bonked head; level = intensity (fades and slows to 0).
      if (lv <= .01) return null;
      return <g transform={at} opacity={Math.min(1, lv * 1.5)}>{Array.from({length: 4}, (_, i) => {
        const a = frame * .14 * (.4 + lv * .6) + i * Math.PI / 2, x = Math.cos(a) * s * .5, y = Math.sin(a) * s * .16, k = s * .1 * (.8 + .2 * Math.sin(a));
        return <path key={i} d={`M ${x} ${y - k} L ${x + k * .3} ${y - k * .3} L ${x + k} ${y} L ${x + k * .3} ${y + k * .3} L ${x} ${y + k} L ${x - k * .3} ${y + k * .3} L ${x - k} ${y} L ${x - k * .3} ${y - k * .3} Z`}
          fill={i % 2 ? '#ffd25e' : '#ffffff'} stroke={ink} strokeWidth={Math.max(1.5, w * .5)} opacity={y < 0 ? .75 : 1}/>;
      })}</g>;
    }
    case 'splat': {
      // Milk splatted on a surface (a visor): level 0 = just hit, 1 = drips run down.
      const random = seededRandom(c.seed), r = s * .5;
      const lobes = Array.from({length: 9}, (_, i) => { const a = i / 9 * Math.PI * 2 + random() * .3; return {a, k: .75 + random() * .45}; });
      const d = lobes.map(({a, k}, i) => `${i ? 'L' : 'M'} ${Math.cos(a) * r * k} ${Math.sin(a) * r * k * .8}`).join(' ') + ' Z';
      return <g transform={at}>
        <path d={d} fill="#fbfbf6" stroke={ink} strokeWidth={w * .8} strokeLinejoin="round"/>
        {[-.4, -.05, .3].map((x, i) => <path key={i} d={`M ${x * r} ${r * .5} L ${x * r} ${r * .5 + r * (.3 + i * .15) * lv}`} stroke="#fbfbf6" strokeWidth={r * .16} strokeLinecap="round"/>)}
        {Array.from({length: 6}, (_, i) => { const a = random() * Math.PI * 2, d2 = r * (1.15 + random() * .4); return <circle key={i} cx={Math.cos(a) * d2} cy={Math.sin(a) * d2 * .8} r={r * (.05 + random() * .06)} fill="#fbfbf6" stroke={ink} strokeWidth={w * .5}/>; })}
      </g>;
    }
    case 'end-card': {
      // Closing card: a line of text and a red subscribe pill.
      return <g transform={at}>
        <text x={0} y={-s * .25} textAnchor="middle" fontFamily={font} fontWeight={700} fontSize={s * .3} fill="#ffffff" stroke="#0b1430" strokeWidth={s * .03} paintOrder="stroke">{c.text ?? ''}</text>
        <rect x={-s * .9} y={s * .1} width={s * 1.8} height={s * .42} rx={s * .21} fill="#e3242b" stroke="#0b1430" strokeWidth={w}/>
        <text x={0} y={s * .4} textAnchor="middle" fontFamily={font} fontWeight={700} fontSize={s * .24} fill="#ffffff">SUBSCRIBE</text>
      </g>;
    }
    case 'flag': {
      // Flag on a pole planted at (x, y) = pole foot; the cloth shows `text` (the planter's vanity).
      const ph = s, fw = s * .55, fh = s * .34, wave = (k: number) => Math.sin(frame * .12 + k) * s * .015, col = c.color ?? '#d6453b';
      return <g transform={at}>
        <rect x={-s * .012} y={-ph} width={s * .024} height={ph} fill="#c9ced8" stroke={ink} strokeWidth={w * .6}/>
        <path d={`M ${s * .012} ${-ph} C ${fw * .33} ${-ph + wave(0)} ${fw * .66} ${-ph - wave(1)} ${fw} ${-ph + wave(2)} L ${fw} ${-ph + fh + wave(2)} C ${fw * .66} ${-ph + fh - wave(1)} ${fw * .33} ${-ph + fh + wave(0)} ${s * .012} ${-ph + fh} Z`} fill="#ffffff" stroke={ink} strokeWidth={w * .8}/>
        <rect x={s * .012} y={-ph + fh * .66} width={fw - s * .012} height={fh * .18} fill={col}/>
        <text x={fw * .5} y={-ph + fh * .52} textAnchor="middle" fontFamily={font} fontWeight={700} fontSize={fh * .36} fill={col}>{c.text ?? ''}</text>
        <circle cx={0} cy={-ph} r={s * .022} fill="#ffd25e" stroke={ink} strokeWidth={w * .5}/>
      </g>;
    }
    case 'lander': {
      // Crew lander: a capsule on four splayed legs with a ladder, round window, hatch and dish. (x, y) = ground centre.
      const bw = s * .5, bh = s * .42, top = -s * .78, col = c.color ?? '#eef1f6';
      return <g transform={at}>
        {[-1, 1].map(k => <g key={k}><path d={`M ${k * bw * .38} ${top + bh * .9} L ${k * bw * .78} 0`} stroke={ink} strokeWidth={w * 1.6}/><ellipse cx={k * bw * .8} cy={0} rx={s * .06} ry={s * .015} fill="#9aa3b2" stroke={ink} strokeWidth={w * .6}/></g>)}
        <path d={`M ${-bw * .18} ${top + bh} L ${-bw * .26} ${top + bh + s * .1} L ${bw * .26} ${top + bh + s * .1} L ${bw * .18} ${top + bh} Z`} fill="#7c8596" stroke={ink} strokeWidth={w}/>
        <path d={`M ${-bw / 2} ${top + bh} L ${-bw * .3} ${top} L ${bw * .3} ${top} L ${bw / 2} ${top + bh} Z`} fill={col} stroke={ink} strokeWidth={w}/>
        <rect x={-bw * .5} y={top + bh * .62} width={bw} height={bh * .1} fill="#d6453b"/>
        <circle cx={-bw * .12} cy={top + bh * .35} r={s * .05} fill="#2a3450" stroke={ink} strokeWidth={w * .8}/>
        <circle cx={-bw * .135} cy={top + bh * .33} r={s * .015} fill="#9fd3ff"/>
        <rect x={bw * .08} y={top + bh * .22} width={bw * .2} height={bh * .36} rx={s * .02} fill="#c9ced8" stroke={ink} strokeWidth={w * .8}/>
        {Array.from({length: 6}, (_, i) => <path key={i} d={`M ${bw * .1} ${top + bh + i * s * .045} L ${bw * .24} ${top + bh + i * s * .045}`} stroke={ink} strokeWidth={w * .6}/>)}
        <path d={`M ${bw * .1} ${top + bh} L ${bw * .1} 0 M ${bw * .24} ${top + bh} L ${bw * .24} 0`} stroke={ink} strokeWidth={w * .7}/>
        <path d={`M 0 ${top} L 0 ${top - s * .12}`} stroke={ink} strokeWidth={w * .8}/>
        <path d={`M ${-s * .07} ${top - s * .15} Q 0 ${top - s * .07} ${s * .07} ${top - s * .15}`} fill="#c9ced8" stroke={ink} strokeWidth={w * .8}/>
      </g>;
    }
    case 'solar-panel': {
      // A flat solar array lying on the ground, seen slightly from above. (x, y) = centre of the front edge.
      const pw = s, depth = s * .16, skew = s * .08, col = c.color ?? '#2d5fb8';
      const cells = [];
      for (let r = 0; r < 3; r++) for (let q = 0; q < 8; q++) {
        const t0 = r / 3, t1 = (r + 1) / 3, x0 = -pw / 2 + q * pw / 8 + skew * t0, x1 = x0 + pw / 8;
        cells.push(<path key={`${r}-${q}`} d={`M ${x0} ${-depth * t0} L ${x1} ${-depth * t0} L ${x1 + skew / 3} ${-depth * t1} L ${x0 + skew / 3} ${-depth * t1} Z`} fill={(q + r) % 2 ? col : '#3a6fd0'} stroke="#9fc0f5" strokeWidth={1.5}/>);
      }
      return <g transform={at}>
        <path d={`M ${-pw / 2} 0 L ${pw / 2} 0 L ${pw / 2} ${s * .02} L ${-pw / 2} ${s * .02} Z`} fill="#9aa3b2" stroke={ink} strokeWidth={w * .6}/>
        {cells}
        <path d={`M ${-pw / 2} 0 L ${pw / 2} 0 L ${pw / 2 + skew} ${-depth} L ${-pw / 2 + skew} ${-depth} Z`} fill="none" stroke={ink} strokeWidth={w}/>
      </g>;
    }
    case 'rover': {
      // Six-wheeled rover; level = wheel turn (0-1 = one full turn), so a level ramp rolls the wheels.
      const L = s, col = c.color ?? '#eef1f6', turn = lv * 360;
      return <g transform={at}>
        <path d={`M ${-L * .42} ${-L * .3} L ${L * .42} ${-L * .3}`} stroke={ink} strokeWidth={w * 1.4}/>
        <rect x={-L * .4} y={-L * .5} width={L * .8} height={L * .2} rx={L * .03} fill={col} stroke={ink} strokeWidth={w}/>
        <rect x={-L * .36} y={-L * .56} width={L * .5} height={L * .06} fill="#2d5fb8" stroke={ink} strokeWidth={w * .6}/>
        <path d={`M ${L * .28} ${-L * .5} L ${L * .28} ${-L * .82}`} stroke={ink} strokeWidth={w}/>
        <rect x={L * .2} y={-L * .92} width={L * .17} height={L * .1} rx={L * .02} fill={col} stroke={ink} strokeWidth={w * .8}/>
        <circle cx={L * .31} cy={-L * .87} r={L * .025} fill="#2a3450"/>
        <path d={`M ${-L * .3} ${-L * .56} L ${-L * .36} ${-L * .78}`} stroke={ink} strokeWidth={w * .7}/>
        <circle cx={-L * .36} cy={-L * .8} r={L * .02} fill="#d6453b"/>
        {[-.32, 0, .32].map(xk => <g key={xk} transform={`translate(${xk * L} ${-L * .11}) rotate(${turn})`}>
          <circle r={L * .11} fill="#3b3f4a" stroke={ink} strokeWidth={w}/>
          <circle r={L * .05} fill="#9aa3b2"/>
          {[0, 60, 120].map(a => <path key={a} d={`M ${-L * .1} 0 L ${L * .1} 0`} transform={`rotate(${a})`} stroke="#6b7280" strokeWidth={w * .5}/>)}
        </g>)}
      </g>;
    }
    case 'phone': return <g transform={at}>
      <rect x={-s * .28} y={-s * .5} width={s * .56} height={s} rx={s * .1} fill="#1d2230" stroke={ink} strokeWidth={w}/>
      <rect x={-s * .22} y={-s * .42} width={s * .44} height={s * .82} rx={s * .05} fill={c.color ?? '#7fd3ff'} opacity={.9}/>
    </g>;
    case 'tablet': return <g transform={at}>
      <rect x={-s * .5} y={-s * .35} width={s} height={s * .7} rx={s * .06} fill="#1d2230" stroke={ink} strokeWidth={w}/>
      <rect x={-s * .43} y={-s * .28} width={s * .86} height={s * .56} rx={s * .03} fill={c.color ?? '#e6f2ff'}/>
      {[0, 1, 2, 3].map(i => <rect key={i} x={-s * .36} y={-s * .2 + i * s * .12} width={s * (i === 3 ? .4 : .7)} height={s * .04} fill="#9aa3b2"/>)}
    </g>;
    case 'rock': {
      const random = seededRandom(c.seed), col = c.color ?? '#a8553a';
      const pts = Array.from({length: 9}, (_, i) => { const a = Math.PI + i / 8 * Math.PI; const r = s * .5 * (.8 + random() * .3); return [Math.cos(a) * r, Math.min(0, Math.sin(a) * r * .75)]; });
      return <g transform={at}>
        <path d={`M ${-s * .5} 0 ${pts.map(([x, y]) => `L ${x} ${y}`).join(' ')} L ${s * .5} 0 Z`} fill={col} stroke={ink} strokeWidth={w}/>
        <path d={`M ${-s * .25} ${-s * .2} Q ${-s * .05} ${-s * .3} ${s * .15} ${-s * .22}`} stroke="#ffffff" strokeWidth={w * .8} fill="none" opacity=".25"/>
      </g>;
    }
    case 'flash': return <rect x={-width} y={-height} width={width * 3} height={height * 3} fill={c.color ?? '#ffffff'}/>;
    case 'dust': {
      // A puff of dust: level 0 = just kicked up, 1 = spread and gone.
      if (lv <= .01 || lv >= .99) return null;
      const random = seededRandom(c.seed), col = c.color ?? '#d9a07a';
      return <g transform={at} opacity={1 - lv}>{Array.from({length: c.count}, (_, i) => { const a = Math.PI + random() * Math.PI, d = s * (.2 + random() * .8) * lv;
        return <circle key={i} cx={Math.cos(a) * d} cy={Math.sin(a) * d * .5} r={s * (.06 + random() * .08) * (.5 + lv)} fill={col}/>; })}</g>;
    }
    case 'timecard': {
      // Time-jump card: "20 minutes later" in a dark pill. size = font size as a fraction of the short side.
      const fs = s, text = c.text ?? '', bw = text.length * fs * .5 + fs * 1.6, bh = fs * 1.7;
      return <g transform={at}>
        <rect x={-bw / 2} y={-bh / 2} width={bw} height={bh} rx={bh / 2} fill="#0b1430" opacity=".86"/>
        <text x={0} y={fs * .35} textAnchor="middle" fontFamily={font} fontWeight={700} fontSize={fs} fill="#ffffff">{text}</text>
      </g>;
    }
    case 'blackhole': {
      // Black hole: a dark shadow ringed by a thin photon ring, a tilted glowing accretion disk whose far side is lensed up
      // over the top (the classic look), slow-turning hot streaks, and a soft halo. (x, y) = centre; size = disk width.
      const R = s * .15, rx = s * .5, ry = rx * .2, id = `bh-${c.seed}`, spin = frame * 1.6, pulse = 1 + .03 * Math.sin(frame * .08);
      const random = seededRandom(c.seed);
      const streaks = Array.from({length: 18}, () => ({r: .45 + random() * .5, a0: random() * 360, len: 30 + random() * 70, w: 2 + random() * 5, sp: .7 + random() * .8}));
      const arc = (rr: number, a0: number, len: number, front: boolean) => { const p = (a: number) => [Math.cos(a * Math.PI / 180) * rx * rr, Math.sin(a * Math.PI / 180) * ry * rr];
        const [x1, y1] = p(a0), [x2, y2] = p(a0 + len); const vis = front ? Math.sin((a0 + len / 2) * Math.PI / 180) > 0 : Math.sin((a0 + len / 2) * Math.PI / 180) <= 0;
        return vis ? `M ${x1} ${y1} A ${rx * rr} ${ry * rr} 0 0 1 ${x2} ${y2}` : ''; };
      return <g transform={at}>
        <defs>
          <radialGradient id={`${id}-halo`}><stop offset="0" stopColor="#ffb35c" stopOpacity=".55"/><stop offset=".35" stopColor="#ff7a2e" stopOpacity=".18"/><stop offset="1" stopColor="#ff7a2e" stopOpacity="0"/></radialGradient>
          <linearGradient id={`${id}-disk`} x1="0" x2="1"><stop offset="0" stopColor="#ff6a1f"/><stop offset=".35" stopColor="#ffd49a"/><stop offset=".5" stopColor="#fff6e6"/><stop offset=".65" stopColor="#ffd49a"/><stop offset="1" stopColor="#ff6a1f"/></linearGradient>
          <radialGradient id={`${id}-lens`} cx=".5" cy="1" r=".9"><stop offset=".55" stopColor="#ffe2b8" stopOpacity="0"/><stop offset=".72" stopColor="#ffd49a" stopOpacity=".95"/><stop offset=".86" stopColor="#ff8a3a" stopOpacity=".6"/><stop offset="1" stopColor="#ff6a1f" stopOpacity="0"/></radialGradient>
        </defs>
        <circle r={rx * 1.25 * pulse} fill={`url(#${id}-halo)`}/>
        {/* far half of the disk (behind the shadow) and its lensed image arching over the top */}
        <ellipse rx={rx} ry={ry} fill="none" stroke={`url(#${id}-disk)`} strokeWidth={ry * .6} opacity=".8"/>
        <ellipse rx={rx * .78} ry={ry * .78} fill="none" stroke="#fff1d6" strokeWidth={ry * .18} opacity=".5"/>
        <path d={`M ${-R * 2.3} 0 A ${R * 2.3} ${R * 2.1} 0 0 1 ${R * 2.3} 0 L ${R * 1.15} 0 A ${R * 1.15} ${R * 1.05} 0 0 0 ${-R * 1.15} 0 Z`} fill={`url(#${id}-lens)`} opacity={.9}/>
        {streaks.map((st, i) => <path key={`b${i}`} d={arc(st.r, st.a0 + spin * st.sp, st.len, false)} stroke="#fff1d6" strokeWidth={st.w} fill="none" strokeLinecap="round" opacity=".5"/>)}
        <circle r={R * 1.12} fill="none" stroke="#fff3dc" strokeWidth={R * .07} opacity=".95"/>
        <circle r={R} fill="#000000"/>
        {/* near half of the disk, drawn in front of the shadow */}
        <path d={`M ${-rx} 0 A ${rx} ${ry} 0 0 0 ${rx} 0`} fill="none" stroke={`url(#${id}-disk)`} strokeWidth={ry * .6}/>
        <path d={`M ${-rx * .78} 0 A ${rx * .78} ${ry * .78} 0 0 0 ${rx * .78} 0`} fill="none" stroke="#ffffff" strokeWidth={ry * .18} opacity=".7"/>
        {streaks.map((st, i) => <path key={`f${i}`} d={arc(st.r, st.a0 + spin * st.sp, st.len, true)} stroke="#ffffff" strokeWidth={st.w} fill="none" strokeLinecap="round" opacity=".7"/>)}
        <path d={`M ${-R * 1.12} ${R * .05} A ${R * 1.12} ${R * .3} 0 0 0 ${R * 1.12} ${R * .05}`} fill="none" stroke="#fff3dc" strokeWidth={R * .05} opacity=".8"/>
      </g>;
    }
    case 'textcard': {
      // Centred lines of text ("|" breaks lines); size = font size as a fraction of the short side.
      const fs = s, lines = (c.text ?? '').split('|');
      return <g transform={at}>{lines.map((l, i) => <text key={i} x={0} y={(i - (lines.length - 1) / 2) * fs * 1.35 + fs * .35} textAnchor="middle" fontFamily={font} fontWeight={i === 0 ? 700 : 600} fontSize={fs * (i === 0 ? 1.1 : 1)} fill={c.color ?? '#ffffff'} stroke="#0b1430" strokeWidth={fs * .12} paintOrder="stroke">{l}</text>)}</g>;
    }
    case 'chat': return <Chat c={c} frame={frame} font={font} width={width} height={height}/>;
  }
  return null;
};

/** Mission chat panel (M4.4 "Mars Has Lag"): a phone-style thread. (x, y) = top-left, size = panel width as a fraction of the
 * frame width. Messages pop in at their frame; the newest sits at the bottom and older ones scroll up out of the panel. */
const BUBBLE = {rook: {bg: '#2f7bf6', fg: '#ffffff', side: 1}, arka: {bg: '#ffd25e', fg: '#1d2230', side: 1}, houston: {bg: '#e9ecf2', fg: '#1d2230', side: -1}, system: {bg: 'none', fg: '#9aa3b2', side: 0}} as const;
const wrap = (text: string, max: number) => {
  const lines: string[] = []; let line = '';
  for (const word of text.split(' ')) { if ((line + ' ' + word).trim().length > max && line) { lines.push(line); line = word; } else line = (line + ' ' + word).trim(); }
  return line ? [...lines, line] : lines;
};
const Chat: React.FC<{c: GagConfig; frame: number; font: string; width: number; height: number}> = ({c, frame, font, width, height}) => {
  const pw = c.size * width, ph = height * .78, x0 = c.x * width, y0 = c.y * height, fs = pw * .06, pad = pw * .05, head = fs * 3.1;
  const maxW = pw * .78, chars = Math.floor((maxW - fs * 1.4) / (fs * .5));
  const shown = (c.messages ?? []).filter(m => frame >= m.frame);
  const items = shown.map(m => {
    const lines = wrap(m.text, chars), photo = m.photo ? fs * 6 : 0, label = m.from === 'houston' || m.note ? fs * 1.2 : 0, bar = m.progress ? fs * 1.6 : 0;
    const bw = Math.min(maxW, Math.max(...lines.map(l => l.length * fs * .5), m.photo ? fs * 9 : 0) + fs * 1.4);
    return {m, lines, photo, label, bar, bw, h: label + photo + lines.length * fs * 1.3 + fs * .9 + bar + fs * .7};
  });
  let y = y0 + ph - pad;
  const placed = items.slice().reverse().map(it => { y -= it.h; return {...it, top: y}; }).filter(it => it.top > y0 + head - it.h);
  return <g>
    <defs><clipPath id={`chat-${Math.round(x0)}`}><rect x={x0} y={y0 + head} width={pw} height={ph - head}/></clipPath></defs>
    <rect x={x0} y={y0} width={pw} height={ph} rx={fs * 1.2} fill="#141a2b" opacity=".94" stroke="#2b3550" strokeWidth={3}/>
    <rect x={x0} y={y0} width={pw} height={head} rx={fs * 1.2} fill="#1d2540"/>
    <rect x={x0} y={y0 + head - fs} width={pw} height={fs} fill="#1d2540"/>
    <circle cx={x0 + pad + fs * .3} cy={y0 + fs * 1.15} r={fs * .3} fill={frame % 40 < 28 ? '#ff5a4f' : '#5a2a2a'}/>
    <text x={x0 + pad + fs} y={y0 + fs * 1.45} fontFamily={font} fontWeight={700} fontSize={fs * 1.05} fill="#ffffff">{c.title ?? 'MISSION CHAT'}</text>
    <text x={x0 + pad} y={y0 + fs * 2.6} fontFamily={font} fontSize={fs * .8} fill="#9aa3b2">{c.subtitle ?? 'Earth ⇄ Mars · 20 min delay'}</text>
    <g clipPath={`url(#chat-${Math.round(x0)})`}>{placed.map(({m, lines, photo, label, bar, bw, top}, i) => {
      const st = BUBBLE[m.from], age = frame - m.frame, k = Math.min(1, age / 6), sc = .6 + .4 * (1 - (1 - k) ** 3) + (age < 10 ? Math.sin(Math.min(1, age / 10) * Math.PI) * .04 : 0);
      if (m.from === 'system') return <text key={i} x={x0 + pw / 2} y={top + fs * 1.2} textAnchor="middle" fontFamily={font} fontSize={fs * .85} fill={st.fg} opacity={k}>{m.text}</text>;
      const bx = st.side > 0 ? x0 + pw - pad - bw : x0 + pad, by = top + label, bh = photo + lines.length * fs * 1.3 + fs * .9;
      const cx = st.side > 0 ? bx + bw : bx, cy = by + bh / 2;
      const pv = m.progress ? levelAt(m.progress as GagConfig['level'], frame) : 0;
      return <g key={i} opacity={k} transform={`translate(${cx} ${cy}) scale(${sc}) translate(${-cx} ${-cy})`}>
        {label > 0 && <text x={st.side > 0 ? bx + bw : bx} y={top + fs * .9} textAnchor={st.side > 0 ? 'end' : 'start'} fontFamily={font} fontWeight={700} fontSize={fs * .75} fill="#9aa3b2">{m.from === 'houston' ? `HOUSTON${m.note ? ` · ${m.note}` : ''}` : m.note}</text>}
        <rect x={bx} y={by} width={bw} height={bh} rx={fs * .8} fill={st.bg}/>
        {m.photo && <g>
          <rect x={bx + fs * .5} y={by + fs * .5} width={bw - fs} height={photo - fs * .4} rx={fs * .4} fill="#d9895a"/>
          <rect x={bx + fs * .5} y={by + photo - fs * 2} width={bw - fs} height={fs * 1.6} fill="#a8553a"/>
          <path d={`M ${bx + bw * .3} ${by + photo - fs * 1.9} l ${bw * .5} 0 l ${fs * .5} ${fs * .7} l ${-bw * .5} 0 Z`} fill="#3a6fd0" stroke="#9fc0f5" strokeWidth={1}/>
          <circle cx={bx + bw * .55} cy={by + fs * 2.1} r={fs * .7} fill="#ffffff" stroke="#1d2230" strokeWidth={2}/>
          <path d={`M ${bx + bw * .55} ${by + fs * 2.8} L ${bx + bw * .55} ${by + photo - fs * 1.9} M ${bx + bw * .55} ${by + fs * 3.3} L ${bx + bw * .7} ${by + fs * 1.6}`} stroke="#ffffff" strokeWidth={fs * .35} strokeLinecap="round"/>
          <text x={bx + bw * .2} y={by + fs * 1.6} fontSize={fs * 1.1}>😎</text>
        </g>}
        {lines.map((l, j) => <text key={j} x={bx + fs * .7} y={by + photo + fs * 1.25 + j * fs * 1.3} fontFamily={font} fontWeight={600} fontSize={fs} fill={st.fg}>{l}</text>)}
        {m.progress && <g>
          {pv < 1 ? <>
            <text x={bx + bw} y={by + bh + fs * .95} textAnchor="end" fontFamily={font} fontSize={fs * .7} fill="#9aa3b2">{`Travelling to Earth… ${Math.floor(pv * 100)}%`}</text>
            <rect x={bx + bw - fs * 9} y={by + bh + fs * 1.2} width={fs * 9} height={fs * .22} rx={fs * .11} fill="#2b3550"/>
            <rect x={bx + bw - fs * 9} y={by + bh + fs * 1.2} width={fs * 9 * pv} height={fs * .22} rx={fs * .11} fill="#7fd3ff"/>
          </> : <text x={bx + bw} y={by + bh + fs * .95} textAnchor="end" fontFamily={font} fontWeight={700} fontSize={fs * .72} fill="#6ee7a0">Delivered ✓</text>}
        </g>}
      </g>;
    })}</g>
  </g>;
};
