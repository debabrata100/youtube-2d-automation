import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {describe, expect, it} from 'vitest';
import {kitSchema} from '../engine/kit/schema';
import {laughPulse, laughShake, poseAt, POSE_IDS} from '../engine/kit/figure';
import {ToonFigure} from '../engine/kit/ToonFigure';

const crew = {
  rook: {suit: '#e6eaf1', bulk: 1.12, suitStyle: 'boxy', features: ['brows', 'mustache', 'antenna'], patch: {color: '#d6453b', text: 'R'}},
  pip: {suit: '#7fcf8a', bulk: 1.3, features: ['glasses'], patch: {color: '#2f8f4a', text: 'P'}},
  nova: {suit: '#b48cf2', bulk: .84, features: ['brows', 'ponytail'], patch: {color: '#6d3fc4', text: 'N'}},
  arka: {suit: '#e8b84a', bulk: 1, features: ['brows', 'lamp'], patch: {color: '#b97a14', text: 'A'}},
};
const figure = (extra: object) => kitSchema.parse({type: 'figure', x: .5, y: .9, height: .4, outfit: 'astronaut', render: 'toon', rim: '#ffb35c', lightAngle: 20,
  poses: [{frame: 0, pose: 'laugh-belly'}], faces: [{frame: 0, face: 'laugh'}], laugh: [{frame: 0, value: 1}], shadow: [{frame: 0, value: .7}],
  thrust: [{frame: 0, value: 0}, {frame: 10, value: 1}], ...extra});

describe('toon crew (M4.5 laughs, M4.6 redesign)', () => {
  it('parses the redesign fields and rejects bad values', () => {
    expect(figure(crew.pip)).toMatchObject({bulk: 1.3, lightAngle: 20, patch: {text: 'P'}});
    expect(kitSchema.safeParse({type: 'figure', x: .5, y: .9, height: .4, poses: [{frame: 0, pose: 'stand'}], bulk: 3}).success).toBe(false);
    expect(kitSchema.safeParse({type: 'figure', x: .5, y: .9, height: .4, poses: [{frame: 0, pose: 'stand'}], laugh: [{frame: 0, value: 2}]}).success).toBe(false);
  });
  it('has the natural laugh poses', () => {
    for (const p of ['laugh-belly', 'laugh-double', 'laugh-back', 'laugh-slap', 'laugh-slap-up', 'laugh-point-back', 'laugh-point-fwd', 'laugh-lean']) expect(POSE_IDS).toContain(p);
  });
  it('shakes the body in a deterministic ha-ha rhythm without moving a still figure', () => {
    const base = poseAt([{frame: 0, pose: 'laugh-belly'}] as never, 0);
    expect(laughShake(base, 0, 7, 3)).toEqual(base);
    const vals = Array.from({length: 30}, (_, f) => laughPulse(f, 3));
    expect(Math.max(...vals)).toBeGreaterThan(.9); expect(Math.min(...vals)).toBe(0);
    expect(laughShake(base, 1, 5, 3)).toEqual(laughShake(base, 1, 5, 3));
  });
  it('renders every crew member, laughing and thrusting, with finite geometry', () => {
    for (const [who, look] of Object.entries(crew)) for (const frame of [0, 5, 12]) {
      const svg = renderToStaticMarkup(<svg>{<ToonFigure config={figure(look) as never} theme={{} as never} width={1080} height={1920} frame={frame} id={who}/>}</svg>);
      expect(svg).not.toMatch(/NaN|Infinity/);
      expect(svg).toContain(`>${(look.patch as {text: string}).text}<`);
    }
  });
});
