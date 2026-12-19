"""Tone-map a kerr.c raw float frame: bloom (quarter-size), ACES filmic, gamma, tiny grain.
python3 post.py in.raw W H out.png [exposure] [bloom]"""
import sys, numpy as np, cv2
f, W, H, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
ex = float(sys.argv[5]) if len(sys.argv) > 5 else 1.0
bl = float(sys.argv[6]) if len(sys.argv) > 6 else 0.08

def post(img, ex=1.0, bl=0.08, seed=0):
    img = img * ex
    small = cv2.resize(img, (img.shape[1] // 4, img.shape[0] // 4), interpolation=cv2.INTER_AREA)
    b1 = cv2.GaussianBlur(small, (0, 0), 2.5); b2 = cv2.GaussianBlur(small, (0, 0), 10); b3 = cv2.GaussianBlur(small, (0, 0), 30)
    bloom = cv2.resize(0.5 * b1 + 0.35 * b2 + 0.15 * b3, (img.shape[1], img.shape[0]), interpolation=cv2.INTER_LINEAR)
    img = img + bl * bloom
    c = img * 0.6
    c = (c * (2.51 * c + 0.03)) / (c * (2.43 * c + 0.59) + 0.14)
    c = np.clip(c, 0, 1) ** (1 / 2.2)
    rng = np.random.default_rng(seed)
    c = c + rng.normal(0, 0.004, c.shape[:2])[..., None]
    return (np.clip(c, 0, 1) * 255 + 0.5).astype(np.uint8)

if __name__ == '__main__':
    img = np.fromfile(f, np.float32).reshape(H, W, 3)
    cv2.imwrite(out, post(img, ex, bl)[:, :, ::-1])
