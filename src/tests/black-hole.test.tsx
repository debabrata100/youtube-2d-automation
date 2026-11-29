import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {describe, expect, it} from 'vitest';
import {kitSchema} from '../engine/kit/schema';
import {Gag} from '../engine/kit/Comedy';

const theme = {line: {color: '#1b1f2e'}, label: {fontFamily: 'Patrick Hand'}} as never;
const gag = (extra: object) => kitSchema.parse({type: 'gag', item: 'blackhole', x: .5, y: .3, size: .9, seed: 3, count: 20, ...extra}) as never;
const draw = (cfg: never, frame: number) => renderToStaticMarkup(<svg><Gag config={cfg} theme={theme} width={1080} height={1920} frame={frame}/></svg>);

describe('black hole and space props (Black Hole Short improvements)', () => {
  it('parses mood and burst and rejects out-of-range values', () => {
    expect(gag({mood: [{frame: 0, value: .2}], burst: [{frame: 0, value: 0}, {frame: 20, value: 1}]})).toMatchObject({mood: [{value: .2}]});
    expect(kitSchema.safeParse({type: 'gag', item: 'blackhole', x: .5, y: .3, size: .9, mood: [{frame: 0, value: 2}]}).success).toBe(false);
  });
  it('renders finite geometry, swirls over time, and shows sparks only during a burst', () => {
    const calm = gag({}), bursting = gag({burst: [{frame: 0, value: 0}, {frame: 20, value: 1}]});
    const a = draw(calm, 0), b = draw(calm, 30);
    expect(a).not.toMatch(/NaN|Infinity/); expect(a).not.toEqual(b);
    expect(draw(bursting, 10).split('<line').length).toBeGreaterThan(10);
    expect(draw(bursting, 25).split('<line').length).toBe(1);
  });
  it('renders the infall, glow, nebula and planet items', () => {
    for (const item of ['infall', 'glow', 'nebula', 'planet']) {
      const svg = draw(kitSchema.parse({type: 'gag', item, x: .5, y: .3, size: .5, seed: 4, count: 8}) as never, 40);
      expect(svg).not.toMatch(/NaN|Infinity/); expect(svg.length).toBeGreaterThan(200);
    }
  });
});
