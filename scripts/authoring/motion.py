"""Physically based motion for the comedy films (M4.5). All positions are group pixels, times are frames.

- jump_poses: anticipation crouch, launch, tucked flight, landing; returns pose keys plus a squash-and-stretch scale track.
- ballistic: a jump arc under constant gravity (planet surfaces).
- flyby: a close swing round a black hole using the Paczynski-Wiita potential, which, unlike plain Newtonian gravity,
  produces the "zoom-whirl" loops real relativistic orbits make near a black hole.
- horizon_fall: radial fall as seen by a distant watcher (Schwarzschild coordinate time): it speeds up, then slows and
  freezes at the horizon, never quite crossing.
"""
import math


def jump_poses(t0, crouch=8, launch=4, air_pose='tuck'):
    """Pose keys and a scale track (anchor at the feet) for a jump that leaves the ground at t0 + crouch."""
    up = t0 + crouch
    poses = [(t0, 'crouch', crouch, 'ease-out-cubic'), (up, 'launch', 3, 'ease-out-back'), (up + launch + 4, air_pose, 8, 'smoothstep')]
    scale_y = [(t0, 1.0), (up - 1, .86, 'ease-out-cubic'), (up + 2, 1.12, 'ease-out-back'), (up + 10, 1.0, 'smoothstep')]
    return poses, scale_y, up


def ballistic(p0, p1, t0, t1, apex_h):
    """Points (frame, x, y) on a parabola from p0 to p1 peaking apex_h px above the higher end (constant gravity)."""
    out, n = [], max(2, t1 - t0)
    for i in range(n + 1):
        u = i / n
        x = p0[0] + (p1[0] - p0[0]) * u
        y = p0[1] + (p1[1] - p0[1]) * u - 4 * apex_h * u * (1 - u)
        out.append((t0 + i, x, y))
    return out


def _pw_path(start, centre, rs, gm, v0, aim, steps, dt):
    x, y = start[0] - centre[0], start[1] - centre[1]
    ax_, ay_ = aim[0] - start[0], aim[1] - start[1]
    n = math.hypot(ax_, ay_)
    vx, vy = v0 * ax_ / n, v0 * ay_ / n
    pts, rmin = [], 1e9
    for _ in range(steps):
        r = math.hypot(x, y)
        rmin = min(rmin, r)
        if r <= rs * 1.05: return pts, rmin, True
        a = -gm / (r - rs) ** 2
        vx += a * x / r * dt; vy += a * y / r * dt
        x += vx * dt; y += vy * dt
        pts.append((x + centre[0], y + centre[1], vx, vy))
    return pts, rmin, False


def flyby(start, centre, frames, periapsis, rs, back_to, search=True):
    """A zoom-whirl swing: leaves `start`, loops round `centre` about once with closest approach near `periapsis`, and heads
    back toward `back_to`. Returns per-frame (x, y, heading_degrees). Speed is highest at the closest point, as in a real orbit."""
    gm = 1.0e7
    best = None
    for off in [i * .02 for i in range(-60, 61)] if search else [0]:
        for v0 in [300 + 40 * k for k in range(0, 25)]:
            aim = (centre[0] + periapsis * (1.6 + off), centre[1] + periapsis * .2)
            pts, rmin, captured = _pw_path(start, centre, rs, gm, v0, aim, 6000, .002)
            if captured or not pts: continue
            # total turning of the velocity vector, and whether it ends heading toward back_to
            hd = [math.atan2(p[3], p[2]) for p in pts]
            turn = sum(((hd[i + 1] - hd[i] + math.pi) % (2 * math.pi)) - math.pi for i in range(len(hd) - 1))
            # first point after the loop that comes back near back_to's distance
            end = min(range(len(pts)), key=lambda i: math.hypot(pts[i][0] - back_to[0], pts[i][1] - back_to[1]) + (0 if i > len(pts) * .3 else 1e9))
            miss = math.hypot(pts[end][0] - back_to[0], pts[end][1] - back_to[1])
            score = abs(abs(turn) - 2.4 * math.pi) * 400 + miss + abs(rmin - periapsis) * 2
            if best is None or score < best[0]: best = (score, pts[:end + 1], rmin, turn)
    _, pts, rmin, turn = best
    # resample by time to `frames` points
    out = []
    for f in range(frames + 1):
        i = round(f / frames * (len(pts) - 1))
        x, y, vx, vy = pts[i]
        out.append((x, y, math.degrees(math.atan2(vy, vx))))
    return out, rmin, math.degrees(turn)


def horizon_fall(start, centre, rs, frames, v_scale):
    """Radial infall seen from far away: dr/dt = -(1 - rs/r) * sqrt(rs/r - rs/r0 + e) * v_scale. Returns per-frame (x, y, r)."""
    r0 = math.hypot(start[0] - centre[0], start[1] - centre[1])
    ux, uy = (start[0] - centre[0]) / r0, (start[1] - centre[1]) / r0
    r, out, e = r0, [], .02
    for _ in range(frames + 1):
        out.append((centre[0] + ux * r, centre[1] + uy * r, r))
        for _ in range(50):
            r -= (1 - rs / r) * math.sqrt(max(0.0, rs / r - rs / r0 + e)) * v_scale / 50
            r = max(r, rs * 1.0001)
    return out


def whirl(start, centre, rs, eps, gm=1.0e7, dt=2e-4, max_steps=400000, side=1):
    """Zoom-whirl orbit in the Paczynski-Wiita potential: start with zero total energy (just enough to escape) and angular
    momentum `eps` above the marginally bound circular orbit (r = 4 rs), so the body whirls round near 4 rs before leaving.
    Smaller eps = more whirls. Returns raw samples (x, y, vx, vy) and the total turning angle in degrees."""
    x, y = start[0] - centre[0], start[1] - centre[1]
    r0 = math.hypot(x, y)
    v0 = math.sqrt(2 * gm / (r0 - rs))
    L = (8 / 3) * math.sqrt(gm * rs) * (1 + eps)
    b = L / v0
    ux, uy = -x / r0, -y / r0                    # unit vector toward the centre
    px, py = -uy * side, ux * side               # sideways (side = -1 mirrors the swing)
    # aim so that the impact parameter is b: velocity direction = toward centre, rotated by asin(b / r0)
    th = math.asin(min(.99, b / r0))
    vx = v0 * (ux * math.cos(th) + px * math.sin(th)); vy = v0 * (uy * math.cos(th) + py * math.sin(th))
    pts, turn, prev = [], 0.0, math.atan2(vy, vx)
    for _ in range(max_steps):
        r = math.hypot(x, y)
        if r < rs * 1.2: return pts, None
        if r > r0 * 1.05 and pts and turn > 1: break
        a = -gm / (r - rs) ** 2
        vx += a * x / r * dt; vy += a * y / r * dt
        x += vx * dt; y += vy * dt
        h = math.atan2(vy, vx); turn += ((h - prev + math.pi) % (2 * math.pi)) - math.pi; prev = h
        pts.append((x + centre[0], y + centre[1], vx, vy))
    return pts, math.degrees(turn)


def resample(pts, frames):
    """Pick `frames`+1 samples evenly in time from raw integration samples: (x, y, heading_degrees)."""
    out = []
    for f in range(frames + 1):
        i = round(f / frames * (len(pts) - 1))
        x, y, vx, vy = pts[i]
        out.append((x, y, math.degrees(math.atan2(vy, vx))))
    return out


def accel_warp(samples, frames, k):
    """Re-time uniformly timed path samples so the first k frames accelerate smoothly from rest (a thruster burn: constant
    acceleration) and the rest move at the path's own timing. Returns `frames`+1 samples."""
    cruise = frames - k / 2
    out = []
    for t in range(frames + 1):
        tau = t * t / (2 * k) if t < k else t - k / 2
        i = min(len(samples) - 1, round(tau / cruise * (len(samples) - 1)))
        out.append(samples[i])
    return out


def thrust_burn(start, direction, t0, k, coast, accel):
    """A straight burn from rest: constant acceleration for k frames, then coasting for `coast` frames. (frame, x, y)."""
    n = math.hypot(*direction); ux, uy = direction[0] / n, direction[1] / n
    out = []
    for t in range(k + coast + 1):
        s = .5 * accel * t * t if t <= k else .5 * accel * k * k + accel * k * (t - k)
        out.append((t0 + t, start[0] + ux * s, start[1] + uy * s))
    return out
