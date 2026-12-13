"""Shot functions only this video needs: fn(t, d, **args) -> BGR uint8 frame of W x H (t = seconds into the shot,
d = shot length). Use the toolkit helpers; anything reusable belongs in scripts/longform instead."""
import numpy as np, cv2
from longform.api import W, H, put, ramp, ease, lerp, still, kb, clip


def example_card(t, d, text):
    img = np.zeros((H, W, 3), np.uint8)
    return put(img, text, W / 2, H / 2 - 60, align='c', op=ramp(t, 0, .4), name='bebas', size=120, weight=None)
