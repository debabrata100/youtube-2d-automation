"""Long video 1: three thumbnail options (1280x720 JPG), built from the film's own images.

python3 scripts/lv1/thumbs.py OUT_DIR
A: Earth in front of the blazing galactic core  + "EARTH AT THE CENTRE?"
B: our rooftop under the centre's sky at 2:40 AM + "NIGHT NEVER COMES"
C: Earth beside the black hole                   + "WOULD WE SURVIVE?"
Text: 2-4 words, huge, high contrast; one subject; readable at phone size (checked at 168x94).
"""
import os, sys, numpy as np, cv2
sys.argv = sys.argv[:1] + sys.argv[1:]
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
out = sys.argv[1] if len(sys.argv) > 1 else '/tmp/thumbs'; os.makedirs(out, exist_ok=True)
sys.argv = ['cut.py']
import cut as C, hero as HR, coldopen as CO, layers as LY
W, H = 1920, 1080

def finish(img, name):
    img = cv2.resize(img, (1280, 720), interpolation=cv2.INTER_AREA); cv2.imwrite(f'{out}/{name}.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, 92])
    small = cv2.resize(img, (168, 94), interpolation=cv2.INTER_AREA); cv2.imwrite(f'{out}/{name}-phone.png', cv2.resize(small, (336, 188), interpolation=cv2.INTER_NEAREST))

def scrim(img, x0, x1, k=.6):
    """Darken a vertical band so the text reads (soft edges)."""
    xx = np.arange(W, dtype=np.float32); m = np.clip(np.minimum(xx - x0, x1 - xx) / 420, 0, 1) ** 1.5 * k
    return (img.astype(np.float32) * (1 - m)[None, :, None]).astype(np.uint8)

def big(img, lines, x, y, size, align='l', colors=None):
    for i, s in enumerate(lines):
        C.put(img, s, x, y + i * int(size * 1.02), align=align, name='bebas', size=size, weight=None, track=0.01,
              color=(colors or {}).get(i, (255, 255, 255)))
    return img

# A: Earth at the centre
bg = HR.core_still().copy()
a = HR.paste(bg, HR.earth_lit(760, .8, -.2, 0.0), W * .30, H * .55)
a = scrim(a, 820, 2400, .6)
finish(big(a, ['EARTH', 'AT THE', 'CENTRE?'], 1880, 150, 250, 'r', {2: (90, 190, 255)}), 'A-earth-at-the-centre')

# B: night never comes
C.T = None
sky = CO.warp(LY.centre_sky(), 1.0, 960, 520)
roof = LY.rooftop_wide(); b = LY.over(sky, cv2.warpAffine(roof, CO.crop2x(roof, 1.0, 960, 520), (W, H), flags=cv2.INTER_LINEAR))
b = scrim(b, 980, 2100, .5)
C.put(b, '2:40 AM', 1860, 70, align='r', name='bebas', size=120, weight=None, color=(255, 236, 205))
finish(big(b, ['NIGHT', 'NEVER', 'COMES'], 1860, 250, 250, 'r', {1: (90, 190, 255)}), 'B-night-never-comes')

# C: would we survive?
bh = CO.clip_frame('BH_AccretionDisk_Sim_360_wide_16x9_1080.mp4', 6.0, '', start=0.0)
c = HR.paste(C.darken(bh, .9), HR.earth_lit(420, -.9, -.1, 0.0), W * .80, H * .66)
c = scrim(c, -200, 900, .5)
finish(big(c, ['WOULD', 'WE', 'SURVIVE?'], 70, 150, 250, 'l', {2: (90, 190, 255)}), 'C-would-we-survive')
print('wrote', sorted(os.listdir(out)))
