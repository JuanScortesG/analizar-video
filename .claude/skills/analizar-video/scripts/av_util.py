"""Shared helpers: subprocess, ffprobe, frame streaming via ffmpeg pipes, image writing, tiny bitmap font.
Only depends on numpy + ffmpeg/ffprobe on PATH (no OpenCV / Pillow)."""
import json, subprocess
from pathlib import Path
import numpy as np


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)


def probe(path):
    """-> dict(fps, width, height, duration, nb_frames, has_audio)"""
    r = run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)])
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    a = any(s.get("codec_type") == "audio" for s in d.get("streams", []))
    def frac(x):
        try:
            n, m = x.split("/"); return float(n) / float(m) if float(m) else 0.0
        except Exception:
            return 0.0
    fps = frac(v.get("avg_frame_rate", "0/1")) or frac(v.get("r_frame_rate", "0/1")) or 30.0
    dur = float(d.get("format", {}).get("duration") or v.get("duration") or 0) or None
    w, h = int(v.get("width", 0)), int(v.get("height", 0))
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd: rot = int(sd["rotation"])
    if abs(rot) in (90, 270): w, h = h, w
    nb = int(v.get("nb_frames") or 0) or (int(round(dur * fps)) if dur else 0)
    return dict(fps=round(fps, 3), width=w, height=h, duration=dur, nb_frames=nb, has_audio=a)


def scaled_size(w, h, width):
    width = min(width, w) if w else width
    hh = int(round(h * width / w / 2)) * 2 if w else width
    return width - width % 2, max(2, hh)


def stream_frames(path, width=160, start=None, end=None, gray=False, fps=None):
    """Yield (index, t_seconds, frame ndarray uint8 HxW or HxWx3) decoding every frame (or at `fps`)."""
    info = probe(path)
    W, H = scaled_size(info["width"], info["height"], width)
    vf = f"scale={W}:{H}:flags=area" + (f",fps={fps}" if fps else "")
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(start)] if start else []) + ["-i", str(path)] + \
          (["-t", str(end - (start or 0))] if end else []) + \
          ["-vf", vf, "-vsync", "passthrough" if not fps else "cfr", "-f", "rawvideo",
           "-pix_fmt", "gray" if gray else "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    ch = 1 if gray else 3
    n = W * H * ch
    rate = fps or info["fps"]
    i = 0
    try:
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            a = np.frombuffer(buf, np.uint8).reshape((H, W) if gray else (H, W, 3))
            yield i, (start or 0) + i / rate, a
            i += 1
    finally:
        p.stdout.close(); p.wait()


def write_image(path, rgb, quality=3):
    """Write HxWx3 uint8 to .jpg/.png through ffmpeg."""
    rgb = np.ascontiguousarray(rgb.astype(np.uint8))
    h, w = rgb.shape[:2]
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-i", "-"]
    if str(path).lower().endswith((".jpg", ".jpeg")):
        cmd += ["-q:v", str(quality)]
    subprocess.run(cmd + [str(path)], input=rgb.tobytes(), capture_output=True)


# ---------------- tiny 3x5 bitmap font for labels ----------------
_F = {
    "0": "111101101101111", "1": "010110010010111", "2": "111001111100111", "3": "111001111001111",
    "4": "101101111001001", "5": "111100111001111", "6": "111100111101111", "7": "111001010010010",
    "8": "111101111101111", "9": "111101111001111", ".": "000000000000010", ":": "000010000010000",
    "-": "000000111000000", " ": "000000000000000", "f": "011100110100100", "t": "010111010010011",
    "s": "011100010001110", "x": "000101010101000", "#": "101111101111101", "/": "001001010100100",
    "g": "011101011001110", "h": "100100111101101", "i": "010000010010010", "j": "001000001101010",
    "k": "100101110101101", "l": "010010010010011", "m": "000111111101101", "n": "000110101101101",
    "o": "000010101101010", "q": "000011101011001", "r": "000011100100100", "u": "000101101101011",
    "w": "000101101111111", "z": "000111001010111", ",": "000000000010100", "=": "000111000111000",
    "a": "000011101101011", "b": "100110101101110", "c": "000011100100011", "d": "001011101101011",
    "e": "000011111100011", "v": "000101101101010", "y": "101101011001110", "p": "000110101110100",
}


def draw_text(img, x, y, text, scale=2, color=(255, 255, 0), bg=(0, 0, 0)):
    text = str(text).lower()
    cw, chh = 4 * scale, 6 * scale
    H, W = img.shape[:2]
    x1, y1 = min(W, x + cw * len(text) + scale), min(H, y + chh + scale)
    if bg is not None and x < W and y < H:
        img[y:y1, x:x1] = bg
    for k, c in enumerate(text):
        g = _F.get(c, _F[" "])
        for r in range(5):
            for q in range(3):
                if g[r * 3 + q] == "1":
                    yy, xx = y + scale + r * scale, x + scale + k * cw + q * scale
                    img[yy:yy + scale, xx:xx + scale] = color
    return img


def draw_dot(img, x, y, r=3, color=(255, 0, 0)):
    H, W = img.shape[:2]
    yy, xx = np.ogrid[:H, :W]
    img[(yy - y) ** 2 + (xx - x) ** 2 <= r * r] = color


def draw_line(img, x0, y0, x1, y1, color=(255, 255, 255), w=1):
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    for k in range(n):
        x = int(round(x0 + (x1 - x0) * k / max(1, n - 1))); y = int(round(y0 + (y1 - y0) * k / max(1, n - 1)))
        img[max(0, y - w // 2):y + w // 2 + 1, max(0, x - w // 2):x + w // 2 + 1] = color


def hexc(rgb):
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb)


def load_meta(out):
    return json.loads((Path(out) / "metadata.json").read_text(encoding="utf-8"))
