/** Where a figure's hands and head are, in group pixels, for placing held props (M4.4).
 * stdin: JSON [{x, y, height, pose, facing?, build?, W, H}]; stdout: JSON [{head, headR, handL, handR, hip}]. */
import {POSES, skeleton, type PoseId} from '../../src/engine/kit/figure';

type Q = {x: number; y: number; height: number; pose: PoseId; facing?: 'left' | 'right'; build?: {head: number; torso: number; arms: number; legs: number}; W: number; H: number};
const chunks: Buffer[] = [];
process.stdin.on('data', c => chunks.push(c));
process.stdin.on('end', () => {
  const qs: Q[] = JSON.parse(Buffer.concat(chunks).toString());
  const out = qs.map(q => {
    const pose = (POSES as Record<string, typeof POSES.stand>)[q.pose] ?? POSES.stand, h = q.height * q.H, s = skeleton(pose, h, q.build);
    const flip = q.facing === 'left' ? -1 : 1, cx = s.hip.x, cy = (s.hip.y + s.neck.y) / 2, a = pose.rotate * Math.PI / 180;
    const map = (p: {x: number; y: number}) => {
      const dx = p.x - cx, dy = p.y - cy, rx = cx + dx * Math.cos(a) - dy * Math.sin(a), ry = cy + dx * Math.sin(a) + dy * Math.cos(a);
      return {x: +(q.x * q.W + flip * rx).toFixed(1), y: +(q.y * q.H + ry).toFixed(1)};
    };
    return {head: map(s.head), headR: +s.headR.toFixed(1), handL: map(s.handL), handR: map(s.handR), hip: map(s.hip)};
  });
  process.stdout.write(JSON.stringify(out));
});
