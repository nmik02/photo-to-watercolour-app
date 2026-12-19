"""Watercolour effect (tone curves, grain, edges).

Usage: python watercolour.py input.jpg output.png
"""
import sys
import cv2
import numpy as np

# tone curves in HSV (OpenCV scale: 0-255, hue 0-179)
V_PTS = [(0,22),(8,36),(24,50),(40,74),(56,130),(72,151),(88,160),(104,219),(120,225),(136,228),
         (160,222),(184,226),(200,233),(216,240),(232,244),(255,247)]
S_PTS = [(0,0),(8,16),(24,26),(40,55),(56,73),(72,87),(88,105),(104,125),(120,148),(136,159),
         (152,168),(168,177),(184,190),(216,190),(255,200)]
HUE_SHIFT = 1

def _lut(pts):
    x, y = zip(*pts)
    l = np.interp(np.arange(256), x, y)
    l = np.maximum.accumulate(l)
    l = cv2.GaussianBlur(l.astype(np.float32).reshape(1, -1), (0, 0), 6, borderType=cv2.BORDER_REPLICATE).ravel()
    return np.clip(l, 0, 255).astype(np.uint8)

# V curves per original saturation band (greys / mid / saturated sky), fitted from the pair
V_LOW  = [(0,10),(48,82),(80,116),(112,145),(144,203),(176,221),(208,237),(240,245),(255,247)]
V_MID  = [(0,20),(16,56),(48,81),(80,144),(112,181),(144,215),(176,226),(208,239),(255,247)]
V_HIGH = [(0,22),(16,45),(48,142),(80,151),(112,225),(144,231),(255,240)]

def tone_map(img):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    S = hsv[..., 1].astype(np.float32)
    V = hsv[..., 2]
    lo, mi, hi = (cv2.LUT(V, _lut(p)).astype(np.float32) for p in (V_LOW, V_MID, V_HIGH))
    w1 = np.clip((S - 20) / 60, 0, 1)      # low -> mid
    w2 = np.clip((S - 80) / 50, 0, 1)      # mid -> high
    v = (lo * (1 - w1) + mi * w1) * (1 - w2) + hi * w2
    hsv[..., 2] = np.clip(v, 0, 255).astype(np.uint8)
    hsv[..., 1] = cv2.LUT(hsv[..., 1], _lut(S_PTS))
    hsv[..., 0] = (hsv[..., 0].astype(int) + HUE_SHIFT) % 180
    return cv2.cvtColor(hsv, cv2.COLOR_HSV2BGR)


def _noise(rng, shape, sigma):
    n = rng.standard_normal(shape).astype(np.float32)
    if sigma > 0:
        n = cv2.GaussianBlur(n, (0, 0), sigma)
    return n / (n.std() + 1e-6)


REF_SIDE = 1311  # long side the grain/brush sizes below were tuned at


def _warp(img, rng, amp, sigma):
    """Tiny low-frequency displacement so edges come out ragged instead of clean."""
    h, w = img.shape[:2]
    dx = _noise(rng, (h, w), sigma) * amp
    dy = _noise(rng, (h, w), sigma) * amp
    xx, yy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    return cv2.remap(img, xx + dx, yy + dy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def watercolour(img, seed=7, detail=0.12, sp=8, sr=18, ragged=1.6, grain=0.11, blotch=0.03,
                speckle=1.7, fine_sr=12, fine_mix=1.0, detail_gain=1.2, flat_thr=6.0, flat_mix=0.9, work_side=REF_SIDE):
    h0, w0 = img.shape[:2]
    s = work_side / max(h0, w0)
    img = cv2.resize(img, (round(w0 * s), round(h0 * s)), interpolation=cv2.INTER_AREA)
    h, w = img.shape[:2]
    rng = np.random.default_rng(seed)

    # 1. brush simplification: flat patches with crisp edges (mean shift), ragged outlines
    base = cv2.bilateralFilter(img, 9, 35, 7)
    base = cv2.pyrMeanShiftFiltering(base, sp, sr)
    base = cv2.medianBlur(base, 5)
    # finer patches where the photo is dark or leafy (trees, grass): keeps angular blotches
    fine_b = cv2.pyrMeanShiftFiltering(cv2.bilateralFilter(img, 7, 25, 5), 5, fine_sr)
    fine_b = cv2.medianBlur(fine_b, 3)
    v = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2HSV)[..., 2].astype(np.float32), (0, 0), 6)
    m = np.clip((125 - v) / 40, 0, 1)[..., None] * fine_mix
    base = (base * (1 - m) + fine_b * m).astype(np.uint8)
    base = _warp(base, rng, ragged, 3.0)
    # large calm areas (sky, cloud body) become one even wash so the steep tone curve can't amplify noise
    gimg = cv2.GaussianBlur(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32), (0, 0), 2)
    grad = cv2.GaussianBlur(np.hypot(cv2.Sobel(gimg, cv2.CV_32F, 1, 0), cv2.Sobel(gimg, cv2.CV_32F, 0, 1)), (0, 0), 4)
    flat = np.clip((flat_thr - grad) / flat_thr, 0, 1)[..., None]
    smooth = cv2.GaussianBlur(base, (0, 0), 7).astype(np.float32)
    base = (base * (1 - flat * flat_mix) + smooth * flat * flat_mix).astype(np.uint8)
    base = cv2.addWeighted(base, 1 - detail, cv2.GaussianBlur(img, (0, 0), 1.0), detail, 0)

    # 2. colour/tone transfer
    wash = tone_map(base).astype(np.float32)
    # the tone curve flattens dark/green texture, so put local contrast back there
    loc = fine_b.astype(np.float32) - cv2.GaussianBlur(fine_b.astype(np.float32), (0, 0), 4)
    hue = cv2.cvtColor(base, cv2.COLOR_BGR2HSV)[..., 0]
    green = cv2.GaussianBlur(((hue > 25) & (hue < 55)).astype(np.float32), (0, 0), 3)[..., None]
    chan = (1 - green) + green * np.array([0.85, 1.0, 1.0], np.float32)
    wash += detail_gain * loc * m * chan

    # 3. paper granulation: pigment density varies (255 - (255 - c) * density);
    #    strongest in mid/light washes, weak in dense dark pigment
    lum = cv2.cvtColor(wash.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32)
    amt = np.clip((lum - 40) / 110, 0.15, 1)
    fine = _noise(rng, (h, w), 0.8)
    mid = _noise(rng, (h, w), 1.8)
    low = _noise(rng, (h, w), 14)
    density = 1 + amt * (grain * (0.6 * fine + 0.4 * mid) + blotch * low)
    sat = cv2.cvtColor(wash.astype(np.uint8), cv2.COLOR_BGR2HSV)[..., 1].astype(np.float32)
    k = np.clip(sat / 150, 0, 1)[..., None]
    cw = np.ones(3, np.float32)   # B, G, R: sky grain shows mostly in G
    wash = 255 - (255 - wash) * (1 + (density[..., None] - 1) * cw)

    # 4. embossed paper relief
    height = 0.6 * fine + 0.4 * mid
    relief = cv2.Sobel(height, cv2.CV_32F, 1, 1, ksize=3)
    wash *= 1 + 0.015 * relief[..., None] * amt[..., None]

    # 5. bare-paper specks along high-contrast edges
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 1.5)
    edge = cv2.GaussianBlur(np.hypot(cv2.Sobel(g, cv2.CV_32F, 1, 0), cv2.Sobel(g, cv2.CV_32F, 0, 1)), (0, 0), 1.5)
    edge = np.clip((edge - 30) / 120, 0, 1)
    spk = (_noise(rng, (h, w), 0.9) > speckle).astype(np.float32)
    spk = np.clip(cv2.GaussianBlur(spk, (0, 0), 0.6) * 2.2, 0, 1) * edge
    wash = wash * (1 - spk[..., None]) + 252 * spk[..., None]

    return np.clip(wash, 0, 255).astype(np.uint8)


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    cv2.imwrite(dst, watercolour(cv2.imread(src)))