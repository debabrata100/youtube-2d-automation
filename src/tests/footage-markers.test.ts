import {describe, expect, it} from 'vitest';
import {footageFile, footageFiles, footageIndex, groupSchema, layerSchema, pathAt, textAt} from '../engine/storyboard/layers';

describe('footage layers', () => {
  const footage = {dir: 'footage/small-world', prefix: 'f_', digits: 5, ext: 'jpg' as const, count: 3, start: 10};
  it('plays one image per frame from start, holding the ends', () => {
    expect(footageIndex(footage, 0)).toBe(0);
    expect(footageIndex(footage, 11)).toBe(1);
    expect(footageIndex(footage, 500)).toBe(2);
    expect(footageFile(footage, 12)).toBe('footage/small-world/f_00002.jpg');
    expect(footageFiles(footage)).toEqual(['footage/small-world/f_00000.jpg', 'footage/small-world/f_00001.jpg', 'footage/small-world/f_00002.jpg']);
  });
  it('validates as a source layer and rejects mixing with an asset or traversal', () => {
    expect(layerSchema.safeParse({id: 'flight', footage}).success).toBe(true);
    expect(layerSchema.safeParse({id: 'flight', footage, asset: 'x'}).success).toBe(false);
    expect(layerSchema.safeParse({id: 'flight', footage: {...footage, dir: '../secret'}}).success).toBe(false);
  });
});

describe('tracked annotations', () => {
  it('interpolates paths and steps texts', () => {
    const path = [{frame: 0, x: 0, y: 0}, {frame: 10, x: 100, y: 50}];
    expect(pathAt(path, 5)).toEqual({x: 50, y: 25});
    expect(pathAt(path, 99)).toEqual({x: 100, y: 50});
    const texts = [{frame: 0, text: '21,000 km'}, {frame: 30, text: '1 million km'}];
    expect(textAt(texts, 29)).toBe('21,000 km');
    expect(textAt(texts, 30)).toBe('1 million km');
  });
  it('accepts ring and chain markers in a group', () => {
    const group = {id: 'g', width: 1080, height: 1920, layers: [{id: 'flight', footage: {dir: 'footage/a', count: 2}}], annotations: [
      {id: 'moon', text: 'MOON', x: 540, y: 300, variant: 'ring', path: [{frame: 0, x: 540, y: 300}, {frame: 30, x: 540, y: 320}], ring: {radius: 30}},
      {id: 'chain', text: '30 EARTHS', x: 540, y: 1400, chain: {to: [{frame: 0, x: 540, y: 300}], count: 30, progress: [{frame: 0, value: 0}, {frame: 30, value: 1}]}},
      {id: 'counter', text: '0 km', x: 540, y: 200, texts: [{frame: 0, text: '21,000 km'}]},
    ]};
    expect(groupSchema.safeParse(group).success).toBe(true);
  });
});
