import React, {useId} from 'react';
import {Img, staticFile} from 'remotion';
import {MotionEffect} from '../motion/primitives/renderer';
import type {AssetRegistry} from '../assets/registry';
import type {IllustrationGroup, IllustrationLayerConfig} from '../storyboard/layers';
import {footageFile, layerAssetIds, pathAt, textAt} from '../storyboard/layers';
import {flowPositionAt, layerStateAt, maskSequenceAt, trackAt, wipeRectAt} from '../motion/layers';
import type {Storyboard, SubjectConfig} from '../storyboard/schema';
import {KitElement} from '../kit/KitElement';
import {getTheme, haloFor, type Theme} from '../style/theme';
import type {ShotKey} from '../storyboard/layers';
import {easeMotion} from '../motion/primitives/schema';
import {ensureFont} from '../style/fonts';
import {NOISE_TILES, boilTile} from '../style/ink';

/** A CSS filter isolates the layer (it becomes its own compositing group), which stops light layers below it from
 * blending into it and its own blend mode from reaching layers beneath; so set one only when it does something. */
const layerFilter = (brightness: number, blur: number, tint = 0): React.CSSProperties | undefined => {
  const parts = [brightness !== 1 && `brightness(${brightness})`, blur > .05 && `blur(${blur.toFixed(2)}px)`,
    tint > .01 && `sepia(${tint.toFixed(3)}) saturate(${(1 + 5 * tint).toFixed(2)}) hue-rotate(${(-40 * tint).toFixed(1)}deg) brightness(${(1 - .35 * tint).toFixed(3)})`].filter(Boolean);
  return parts.length ? {filter: parts.join(' ')} : undefined;
};
/** Shot at a frame: hold before the first key; a `cut` key jumps (holds the previous shot until its frame); other keys
 * are reached with their easing (smoothstep by default). */
export const shotAt = (shots: ShotKey[], frame: number) => {
  if (frame <= shots[0].frame) return shots[0];
  const i = shots.findIndex(k => k.frame > frame);
  if (i < 0) return shots.at(-1)!;
  const a = shots[i - 1], b = shots[i];
  if (b.cut) return a;
  const t = (frame - a.frame) / (b.frame - a.frame), e = b.ease ? easeMotion(t, b.ease) : t * t * (3 - 2 * t);
  return {...b, zoom: a.zoom + (b.zoom - a.zoom) * e, x: a.x + (b.x - a.x) * e, y: a.y + (b.y - a.y) * e};
};
/** The camera move for a layer at `depth` (1 = moves with the shot; background < 1 moves less, foreground > 1 more). */
export const shotTransform = (shots: ShotKey[], frame: number, width: number, height: number, depth: number) => {
  const s = shotAt(shots, frame), cx = width / 2, cy = height / 2;
  const zoom = Math.max(.05, 1 + (s.zoom - 1) * depth), fx = cx + (s.x - cx) * depth, fy = cy + (s.y - cy) * depth;
  return `translate(${cx} ${cy}) scale(${zoom.toFixed(4)}) translate(${(-fx).toFixed(2)} ${(-fy).toFixed(2)})`;
};

const Layer: React.FC<{layer: IllustrationLayerConfig; frame: number; group: IllustrationGroup; assets: AssetRegistry; prefix: string; theme?: Theme}> = ({layer, frame, group, assets, prefix, theme}) => {
  const id = `${prefix}-${layer.id}`, state = layerStateAt(layer, frame);
  const source = layer.asset ? staticFile(assets.resolve(layer.asset).path) : layer.footage ? staticFile(footageFile(layer.footage, frame)) : null;
  const anchor = layer.anchor ?? {x: group.width / 2, y: group.height / 2};
  const image = source ? <image href={source} width={group.width} height={group.height} preserveAspectRatio={layer.footage ? 'xMidYMid slice' : 'xMidYMid meet'}/> : null;
  const texture = layer.textureDrift;
  const phase = texture ? frame * 2 * Math.PI / texture.periodFrames : 0;
  const flow=layer.flow, pad=layer.maskPadding??0;
  const maskBounds={x:-pad,y:-pad,width:group.width+2*pad,height:group.height+2*pad};
  const flowPosition=flow?.type==='directional'?flowPositionAt(flow,frame):0;
  const flowSequence=flow?.type==='path'?maskSequenceAt(flow.maskKeys,frame):null;
  const art = <g transform={`translate(${state.x} ${state.y}) translate(${anchor.x} ${anchor.y}) scale(${state.scale})${state.rotate ? ` rotate(${state.rotate})` : ''} translate(${-anchor.x} ${-anchor.y})`} style={layerFilter(state.brightness, layer.blur ? trackAt(frame, layer.blur, 0) : 0, layer.tint ? trackAt(frame, layer.tint, 0) : 0)}>
    {image}
    {layer.kit && theme && <KitElement config={layer.kit} theme={theme} width={group.width} height={group.height} frame={frame} id={`${id}-kit`}/>}
    {texture && <g mask={`url(#${id}-self)`} opacity={texture.opacity}><g transform={`translate(${Math.sin(phase) * texture.x} ${Math.cos(phase) * texture.y})`}>{image}</g></g>}
    {flow && <g mask={`url(#${id}-self)`} opacity={flow.opacity}>{flowSequence?<rect width={group.width} height={group.height} fill="#fff0b4" mask={`url(#${id}-flow-path)`}/>:<rect {...(flow.type==='directional'?flow.bounds:{})} fill={`url(#${id}-flow-gradient)`}/>}</g>}
    {layer.effects?.map(effect=><MotionEffect key={effect.id} config={effect} frame={frame} width={group.width} height={group.height} prefix={id}/>)}
  </g>;
  let content = art;
  if (layer.reveal) content = <g mask={`url(#${id}-reveal)`}>{content}</g>;
  for (let i = (layer.masks?.length ?? 0) - 1; i >= 0; i--) content = <g mask={`url(#${id}-mask-${i})`}>{content}</g>;
  const reveal = layer.reveal;
  const wipe = reveal?.type === 'wipe' ? wipeRectAt(reveal, frame) : null;
  const sequence = reveal?.type === 'mask-sequence' ? maskSequenceAt(reveal.keys, frame) : null;
  let gradient: React.ReactNode = null;
  if (reveal?.type === 'wipe' && reveal.feather) {
    const b = reveal.bounds, p = trackAt(frame, reveal.progress, 0), f = reveal.feather;
    const vertical = reveal.direction === 'up' || reveal.direction === 'down', reverse = reveal.direction === 'up' || reveal.direction === 'left';
    const origin = vertical ? b.y : b.x, extent = vertical ? b.height : b.width;
    const front = reverse ? origin + extent + f - p * (extent + 2 * f) : origin - f + p * (extent + 2 * f);
    const whiteFirst=reverse===Boolean(reveal.invert);
    gradient = <linearGradient id={`${id}-gradient`} gradientUnits="userSpaceOnUse" x1={vertical ? 0 : front - f} x2={vertical ? 0 : front + f} y1={vertical ? front - f : 0} y2={vertical ? front + f : 0}><stop offset="0" stopColor={whiteFirst?'white':'black'}/><stop offset="1" stopColor={whiteFirst?'black':'white'}/></linearGradient>;
  }
  const shot = layer.screen || !group.shots ? null : shotTransform(group.shots, frame, group.width, group.height, layer.depth ?? 1);
  return <g data-illustration-layer={layer.id} opacity={state.opacity} transform={shot ?? undefined}>
    <defs>
      {(texture||flow||layer.effects?.some(e=>e.clipToSource)) && <mask id={`${id}-self`} maskUnits="userSpaceOnUse" x="0" y="0" width={group.width} height={group.height} style={{maskType: 'alpha'}}>{image}</mask>}
      {flow?.type==='directional'&&<linearGradient id={`${id}-flow-gradient`} gradientUnits="userSpaceOnUse" x1={flow.direction==='up'||flow.direction==='down'?0:flowPosition-flow.bandWidth} x2={flow.direction==='up'||flow.direction==='down'?0:flowPosition+flow.bandWidth} y1={flow.direction==='up'||flow.direction==='down'?flowPosition-flow.bandWidth:0} y2={flow.direction==='up'||flow.direction==='down'?flowPosition+flow.bandWidth:0}><stop offset="0" stopColor="#fff0b4" stopOpacity="0"/><stop offset=".5" stopColor="#fff0b4" stopOpacity="1"/><stop offset="1" stopColor="#fff0b4" stopOpacity="0"/></linearGradient>}
      {flowSequence&&<mask id={`${id}-flow-path`} maskUnits="userSpaceOnUse" x="0" y="0" width={group.width} height={group.height} style={{maskType:'alpha'}}><image href={staticFile(assets.resolve(flowSequence.previous).path)} width={group.width} height={group.height} opacity={1-flowSequence.mix}/>{flowSequence.next!==flowSequence.previous&&<image href={staticFile(assets.resolve(flowSequence.next).path)} width={group.width} height={group.height} opacity={flowSequence.mix}/>}</mask>}
      {layer.masks?.map((mask, i) => <mask key={i} id={`${id}-mask-${i}`} maskUnits="userSpaceOnUse" {...maskBounds} style={{maskType: mask.mode === 'inverse-alpha' ? 'luminance' : 'alpha'}}>
        {mask.mode === 'inverse-alpha' && <rect {...maskBounds} fill="white"/>}
        <image href={staticFile(assets.resolve(mask.asset).path)} width={group.width} height={group.height} filter={mask.mode === 'inverse-alpha' ? `url(#${prefix}-black)` : undefined}/>
      </mask>)}
      {gradient}
      {reveal && <mask id={`${id}-reveal`} maskUnits="userSpaceOnUse" {...maskBounds} style={{maskType: reveal.type === 'wipe' ? 'luminance' : 'alpha'}}>
        {reveal.type==='wipe'&&reveal.invert&&!gradient&&<rect {...maskBounds} fill="white"/>}
        {wipe && (gradient ? <rect {...(reveal.type === 'wipe' ? reveal.bounds : {})} fill={`url(#${id}-gradient)`}/> : <rect {...wipe} fill={reveal.type==='wipe'&&reveal.invert?'black':'white'}/>)}
        {sequence && <><image href={staticFile(assets.resolve(sequence.previous).path)} width={group.width} height={group.height}/>{sequence.next !== sequence.previous && <image href={staticFile(assets.resolve(sequence.next).path)} width={group.width} height={group.height} opacity={sequence.mix}/>}</>}
      </mask>}
    </defs>
    {content}
  </g>;
};

type Label = NonNullable<IllustrationGroup['annotations']>[number];
/** Plain: outlined text (legacy look). Pill: themed rounded label with a dot-anchored leader line. Ink: hand-written note with an arrow. */
const InkNote: React.FC<{label: Label; opacity: number; theme?: Theme}> = ({label, opacity, theme}) => {
  const color = label.color ?? theme?.palette.text.accent ?? '#e0262b', font = theme?.label.fontFamily ?? 'Arial, sans-serif', weight = theme?.label.fontWeight ?? 400;
  const s = label.pop ? .55 + .45 * easeMotion(opacity, 'ease-out-back') : 1, cy = label.y - label.size * .33;
  const c = label.connector, w = Math.max(2.5, label.size * .07);
  const head = c ? (() => {
    const a = Math.atan2(c.to.y - c.from.y, c.to.x - c.from.x), k = label.size * .45;
    return `M ${c.to.x - k * Math.cos(a - .45)} ${c.to.y - k * Math.sin(a - .45)} L ${c.to.x} ${c.to.y} L ${c.to.x - k * Math.cos(a + .45)} ${c.to.y - k * Math.sin(a + .45)}`;
  })() : null;
  // The halo is for contrast, so it takes the opposite brightness of the text: the theme's dark halo behind light text,
  // a light halo behind dark text (e.g. navy notes on a daytime sky). A dark halo around dark text just smudges it.
  const halo = haloFor(color, theme?.label.halo);
  const mid = c ? {x: (c.from.x + c.to.x) / 2 + (c.to.y - c.from.y) * .12, y: (c.from.y + c.to.y) / 2 - (c.to.x - c.from.x) * .12} : null;
  return <g opacity={Math.min(1, opacity * 1.5)}>
    {c && mid && <g opacity={Math.max(0, Math.min(1, opacity * 2 - .6))}>
      <path d={`M ${c.from.x} ${c.from.y} Q ${mid.x} ${mid.y} ${c.to.x} ${c.to.y}`} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round"/>
      <path d={head!} fill="none" stroke={color} strokeWidth={w} strokeLinecap="round" strokeLinejoin="round"/>
    </g>}
    {halo && <text x={label.x} y={label.y} textAnchor={label.anchor} fill={halo} fontFamily={font} fontWeight={weight} fontSize={label.size}
      stroke={halo} strokeWidth={label.size * .2} strokeLinejoin="round" opacity=".78"
      transform={s !== 1 ? `translate(${label.x} ${cy}) scale(${s}) translate(${-label.x} ${-cy})` : undefined}>{label.text}</text>}
    <text x={label.x} y={label.y} textAnchor={label.anchor} fill={color} fontFamily={font} fontWeight={weight} fontSize={label.size}
      stroke={color} strokeWidth={label.size * .035} strokeLinejoin="round"
      transform={s !== 1 ? `translate(${label.x} ${cy}) scale(${s}) translate(${-label.x} ${-cy})` : undefined}>{label.text}</text>
  </g>;
};
/** Ring marker: a circle around a (tracked) point with outlined text beside it. */
const RingMarker: React.FC<{label: Label; opacity: number; theme?: Theme}> = ({label, opacity, theme}) => {
  const color = label.color ?? '#ffd25e', r = label.ring?.radius ?? 38, sw = label.ring?.width ?? 4;
  const dx = label.ring?.dx ?? r + label.size * .45, dy = label.ring?.dy ?? label.size * .35;
  const s = label.pop ? .6 + .4 * easeMotion(Math.min(1, opacity), 'ease-out-back') : 1;
  const font = theme?.label.fontFamily ?? 'Arial, sans-serif', weight = 800;
  return <g opacity={opacity}>
    <circle cx={label.x} cy={label.y} r={r * s} fill="none" stroke="#000" strokeOpacity=".45" strokeWidth={sw + 4}/>
    <circle cx={label.x} cy={label.y} r={r * s} fill="none" stroke={color} strokeWidth={sw}/>
    <text x={label.x + dx} y={label.y + dy} textAnchor={label.anchor} fill={color} fontFamily={font} fontWeight={weight} fontSize={label.size}
      stroke="#0b0d18" strokeWidth={label.size * .18} strokeLinejoin="round" paintOrder="stroke" letterSpacing={label.size * .04}>{label.text}</text>
  </g>;
};
/** A row of touching circles from the point to `chain.to`, drawn in by `progress`, with the text beside the middle. */
const ChainMarker: React.FC<{label: Label; frame: number; opacity: number; theme?: Theme}> = ({label, frame, opacity, theme}) => {
  const c = label.chain!, to = pathAt(c.to, frame), n = c.count;
  const vx = to.x - label.x, vy = to.y - label.y, len = Math.hypot(vx, vy), r = len / (2 * n);
  const p = c.progress ? trackAt(frame, c.progress, 1) : 1, color = label.color ?? '#9fd4ff';
  const nx = len ? -vy / len : 0, ny = len ? vx / len : 0, mid = {x: label.x + vx / 2 + nx * c.labelOffset, y: label.y + vy / 2 + ny * c.labelOffset};
  const font = theme?.label.fontFamily ?? 'Arial, sans-serif';
  return <g opacity={opacity}>
    {Array.from({length: n}, (_, i) => {
      const a = Math.max(0, Math.min(1, p * n - i));
      if (a <= 0) return null;
      const t = (i + .5) / n;
      return <circle key={i} cx={label.x + vx * t} cy={label.y + vy * t} r={r * (.55 + .45 * a)} fill={color} fillOpacity={c.fillOpacity * a}
        stroke={color} strokeOpacity={.9 * a} strokeWidth={Math.max(1.2, r * .14)}/>;
    })}
    <text x={mid.x} y={mid.y + label.size * .35} textAnchor={label.anchor} fill={color} fontFamily={font} fontWeight={800} fontSize={label.size}
      stroke="#0b0d18" strokeWidth={label.size * .18} strokeLinejoin="round" paintOrder="stroke" opacity={Math.max(0, Math.min(1, p * 1.4 - .4))}>{label.text}</text>
  </g>;
};
const Annotation: React.FC<{label: Label; frame: number; opacity: number; theme?: Theme}> = ({label: raw, frame, opacity, theme}) => {
  if (opacity <= 0) return null;
  const at = raw.path ? pathAt(raw.path, frame) : null;
  const label = at || raw.texts ? {...raw, ...(at ?? {}), text: raw.texts ? textAt(raw.texts, frame) : raw.text} : raw;
  if (label.chain) return <ChainMarker label={label} frame={frame} opacity={opacity} theme={theme}/>;
  if (label.variant === 'ring') return <RingMarker label={label} opacity={opacity} theme={theme}/>;
  if (label.variant === 'ink') return <InkNote label={label} opacity={opacity} theme={theme}/>;
  const pill = label.variant === 'pill';
  const fg = label.color ?? (pill ? theme?.palette.label.fg ?? '#fff6e8' : '#fff1dc'), bg = theme?.palette.label.bg ?? '#1a1226', line = pill ? theme?.palette.label.line ?? '#ffd6a0' : '#ffd6a0';
  const font = theme?.label.fontFamily ?? 'Arial, sans-serif', weight = pill ? theme?.label.fontWeight ?? 800 : 700;
  const w = label.text.length * label.size * .58 + label.size * 1.1, h = label.size * 1.5;
  const x0 = label.anchor === 'start' ? label.x - label.size * .55 : label.anchor === 'end' ? label.x - w + label.size * .55 : label.x - w / 2;
  // Pop: scale in with overshoot as the label fades in (label anchored at its pill centre).
  const s = label.pop ? .55 + .45 * easeMotion(opacity, 'ease-out-back') : 1, cx = x0 + w / 2, cy = label.y - label.size * .33;
  return <g opacity={opacity} transform={s !== 1 ? `translate(${cx} ${cy}) scale(${s}) translate(${-cx} ${-cy})` : undefined}>
    {label.connector && <>
      <line x1={label.connector.from.x} y1={label.connector.from.y} x2={label.connector.to.x} y2={label.connector.to.y} stroke={line} strokeWidth={pill ? 4 : 2} opacity={pill ? 1 : .75} strokeLinecap={pill ? 'round' : undefined}/>
      {pill && <circle cx={label.connector.to.x} cy={label.connector.to.y} r={7} fill={line} stroke={bg} strokeWidth={3}/>}
    </>}
    {pill && <rect x={x0} y={label.y - label.size * 1.08} width={w} height={h} rx={theme?.label.radius ?? 18} fill={bg} opacity=".92"/>}
    <text x={label.x} y={label.y} textAnchor={label.anchor} fill={fg} fontFamily={font} fontWeight={weight} fontSize={label.size} {...(pill ? {} : {stroke: '#241721', strokeWidth: 5, paintOrder: 'stroke'})}>{label.text}</text>
  </g>;
};

export const LayeredSubject: React.FC<{group: IllustrationGroup; subject: SubjectConfig; frame: number; storyboard: Storyboard; assets: AssetRegistry; scale?: number}> = ({group, subject, frame, storyboard, assets, scale = 1}) => {
  const prefix = useId().replace(/[^a-zA-Z0-9-]/g, '');
  const width = storyboard.format.width * subject.size, height = width * group.height / group.width;
  const local = frame + (subject.timeOffset ?? 0);
  const references = [...new Set(group.layers.flatMap(layerAssetIds))];
  const footage = group.layers.flatMap(l => l.footage ? [staticFile(footageFile(l.footage, local))] : []);
  const theme = storyboard.themeId ? getTheme(storyboard.themeId) : undefined;
  ensureFont(theme?.label.fontFamily);
  const ink = theme?.ink, boil = ink ? boilTile(ink.seed + Math.floor(Math.max(0, local) * ink.fps / storyboard.format.fps)) : null, tile = ink ? 4 / ink.frequency : 0;
  return <div style={{position: 'absolute', left: storyboard.format.width * subject.x - width / 2, top: storyboard.format.height * subject.y - height / 2, width, height, transform: `scale(${scale})`}}>
    <svg width={width} height={height} viewBox={`0 0 ${group.width} ${group.height}`} style={{overflow: 'visible'}}>
      <defs><filter id={`${prefix}-black`}><feColorMatrix type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 1 0"/></filter></defs>
      {ink && boil && <defs><filter id={`${prefix}-ink`} filterUnits="userSpaceOnUse" x={-group.width * .05} y={-group.height * .05} width={group.width * 1.1} height={group.height * 1.1}>
        <feImage href={NOISE_TILES[boil.index]} x={-boil.dx * tile} y={-boil.dy * tile} width={tile} height={tile} preserveAspectRatio="none" result="tile"/>
        <feTile in="tile" result="noise"/>
        <feDisplacementMap in="SourceGraphic" in2="noise" scale={ink.amplitude * 2} xChannelSelector="R" yChannelSelector="G"/>
      </filter></defs>}
      <g filter={ink ? `url(#${prefix}-ink)` : undefined}>
        {group.layers.map(layer => <Layer key={layer.id} layer={layer} frame={local} group={group} assets={assets} prefix={prefix} theme={theme}/>)}
        {group.annotations?.map(label => <Annotation key={label.id} label={label} frame={local} opacity={trackAt(local, label.opacity, 1)} theme={theme}/>)}
      </g>
    </svg>
    {/* Remotion loading gates also cover native SVG image/mask references. */}
    <div style={{position: 'absolute', width: 1, height: 1, overflow: 'hidden', opacity: 0, pointerEvents: 'none'}}>{references.map(id => <Img key={id} src={staticFile(assets.resolve(id).path)} style={{width: 1, height: 1}}/>)}{footage.map(src => <Img key={src} src={src} style={{width: 1, height: 1}}/>)}{ink && NOISE_TILES.map(src => <Img key={src} src={src} style={{width: 1, height: 1}}/>)}</div>
  </div>;
};
