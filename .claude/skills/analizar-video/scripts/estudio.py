"""estudio.py — technical analysis for the "estudiar" mode. numpy + ffmpeg only.
Works on an output dir produced by analizar.py (reads metadata.json -> video path).

  estudio.py auto   OUT [--start S --end S]          shots + timing + camera + palette + audio + sheets
  estudio.py shots  OUT [--start S --end S]          motion.csv, shots.json, motion.png
  estudio.py sheet  OUT --from F --to F [--step 1] [--cols 6] [--width 300] [--crop x,y,w,h] [--name N]
  estudio.py onion  OUT --from F --to F [--step 2] [--crop x,y,w,h] [--name N]
  estudio.py frames OUT --from F --to F [--step 1] [--crop x,y,w,h]   full-res stills
  estudio.py track  OUT --from F --to F --box x,y,w,h [--search 48] [--scale-px PX --scale-unit U] [--name N]
  estudio.py palette OUT                              palette.json, palette.png (needs shots.json)
  estudio.py audio  OUT                               audio.json, audio.png (beats, onsets, sync with cuts)
Frame numbers F are source-video frame indices (as in frame names fNNNNN); boxes/crops in source pixels.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from av_util import (probe, stream_frames, write_image, draw_text, draw_dot, draw_line, hexc, load_meta,  # noqa
                     scaled_size, run)
import subprocess

AW = 192  # analysis width


def ctx(out):
    out = Path(out).resolve()
    meta = load_meta(out)
    video = meta["video"]["path"]
    info = probe(video)
    sdir = out / "estudio"; sdir.mkdir(exist_ok=True)
    return out, meta, video, info, sdir


def luma(rgb):
    return rgb[..., 0] * 0.299 + rgb[..., 1] * 0.587 + rgb[..., 2] * 0.114


def phase_shift(a, b, win, A=None):
    A = np.fft.fft2(a * win) if A is None else A
    B = np.fft.fft2(b * win)
    R = A * np.conj(B); R /= np.abs(R) + 1e-9
    r = np.fft.ifft2(R).real
    y, x = np.unravel_index(np.argmax(r), r.shape)
    H, W = r.shape
    if y > H // 2: y -= H
    if x > W // 2: x -= W
    return float(x), float(y), float(r.max()), B


# ======================= shots / timing / camera =======================
def shots(out, start=None, end=None, quiet=False):
    out, meta, video, info, sdir = ctx(out)
    fps = info["fps"]
    rows, prev, prevh, prevg, prevF = [], None, None, None, None
    win = None
    for i, t, f in stream_frames(video, AW, start, end):
        g = luma(f.astype(np.float32))
        q = (f >> 4).reshape(-1, 3).astype(np.int32)
        h = np.concatenate([np.bincount(q[:, c], minlength=16) for c in range(3)]).astype(np.float32)
        h /= h.sum() / 3
        # thumbnail ~48 px wide, z-normalised: structural similarity for cut detection
        st = max(1, g.shape[1] // 48)
        th = g[:g.shape[0] // st * st, :g.shape[1] // st * st].reshape(g.shape[0] // st, st, -1, st).mean((1, 3))
        th = ((th - th.mean()) / (th.std() + 1e-6)).ravel()
        my, mx = int(g.shape[0] * 0.1), int(g.shape[1] * 0.1)  # ignore borders (watermarks, letterbox)
        gc_ = g[my:-my, mx:-mx]
        gc_ = gc_[:gc_.shape[0] // 16 * 16, :gc_.shape[1] // 16 * 16]
        gc_ = gc_.reshape(gc_.shape[0] // 2, 2, gc_.shape[1] // 2, 2).mean((1, 3))  # half res, FFT-friendly
        if win is None:
            win = np.outer(np.hanning(gc_.shape[0]), np.hanning(gc_.shape[1])).astype(np.float32)
        if prevg is None:
            rows.append([i, t, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]); prevg, prevh, prevt = gc_, h, th
            prevfull = g; continue
        diff = float(np.abs(g - prevfull).mean())
        hd = float(0.5 * np.abs(h - prevh).sum() / 3)
        sd = float(1 - (th * prevt).mean())
        if diff > 0.3:
            dx, dy, conf, prevF = phase_shift(prevg, gc_, win, prevF)
        else:
            dx, dy, conf, prevF = 0.0, 0.0, 1.0, None
        dx, dy = (0.0 if abs(dx) <= 1 else dx * 2), (0.0 if abs(dy) <= 1 else dy * 2)  # back to analysis px
        rows.append([i, t, diff, hd, -dx, -dy, conf, sd])
        prevg, prevh, prevt, prevfull = gc_, h, th, g
    if not rows:
        sys.exit("no frames decoded")
    R = np.array(rows, dtype=np.float64)
    off = int(round((start or 0) * fps))
    R[:, 0] += off
    diff, hd = R[:, 2], R[:, 3]
    # cut detection: histogram jump that stands out from its neighbourhood
    # cut = isolated spike of structural dissimilarity (new image that then stays stable),
    # or a big colour-histogram jump; continuous fast motion / whip pans give runs of high values instead
    sd = R[:, 7]
    cuts = [0]; cand_sc = 0.0
    for k in range(1, len(R)):
        nb = max(sd[k - 1] if k > 1 else 0, sd[k + 1] if k + 1 < len(R) else 0)
        nbh = max(hd[k - 1] if k > 1 else 0, hd[k + 1] if k + 1 < len(R) else 0)
        if (sd[k] > 0.7 and sd[k] > 1.35 * nb) or (hd[k] > 0.3 and hd[k] > 2.5 * nbh):
            sc = sd[k] + hd[k]
            if k - cuts[-1] >= 4:
                cuts.append(k); cand_sc = sc
            elif len(cuts) > 1 and sc > cand_sc:  # two candidates too close: keep the stronger one
                cuts[-1] = k; cand_sc = sc
    cuts.append(len(R))
    # duplicate (held) frames: diff far below the shot's typical motion
    noise = max(0.25, float(np.percentile(diff[diff > 0], 10)) if (diff > 0).any() else 0.25)
    dup_thr = min(1.2, max(0.45, noise * 1.6))
    dup = (diff < dup_thr).astype(int)
    for c in cuts[:-1]:
        dup[c] = 0
    sc = AW / info["width"] if info["width"] else 1
    shots_ = []
    for s, e in zip(cuts[:-1], cuts[1:]):
        seg = R[s:e]; n = e - s
        d = dup[s:e].copy(); d[0] = 0
        runs, cur = [], 1
        for v in d[1:]:
            if v: cur += 1
            else: runs.append(cur); cur = 1
        runs.append(cur)
        runs_arr = np.array(runs)
        uniq = int((d == 0).sum())
        dps = uniq / (n / fps)
        hist = {str(k): int((runs_arr == k).sum()) for k in range(1, 5)}
        hist["5+"] = int((runs_arr >= 5).sum())
        mode = int(np.bincount(np.minimum(runs_arr, 6)).argmax()) if len(runs_arr) else 1
        good = seg[1:][seg[1:, 6] > 0.08] if n > 1 else seg[:0]
        cdx = good[:, 4].sum() / sc if len(good) else 0.0
        cdy = good[:, 5].sum() / sc if len(good) else 0.0
        sx = good[:, 4].std() / sc if len(good) > 2 else 0.0
        sy = good[:, 5].std() / sc if len(good) > 2 else 0.0
        flips = int((np.diff(np.sign(good[:, 4])) != 0).sum() + (np.diff(np.sign(good[:, 5])) != 0).sum()) if len(good) > 3 else 0
        cam = []
        W, H = info["width"], info["height"]
        if abs(cdx) > 0.08 * W: cam.append("paneo " + ("izq->der (contenido se mueve a la izq)" if cdx < 0 else "der->izq (contenido se mueve a la der)"))
        if abs(cdy) > 0.08 * H: cam.append("tilt " + ("hacia abajo (contenido sube)" if cdy < 0 else "hacia arriba (contenido baja)"))
        if len(good) > 6 and flips > 0.5 * len(good) and (sx + sy) > 1.5: cam.append("temblor/shake")
        shots_.append(dict(
            shot=len(shots_) + 1, f_start=int(seg[0, 0]), f_end=int(seg[-1, 0]), t_start=round(seg[0, 1], 3),
            t_end=round(seg[-1, 1] + 1 / fps, 3), frames=n, seconds=round(n / fps, 3),
            drawings_per_sec=round(dps, 1), on_twos_hint=rate_hint(dps / fps, fps),
            hold_runs=hist, longest_hold_frames=int(runs_arr.max()), motion_energy=round(float(seg[:, 2].mean()), 2),
            camera_px=dict(dx=round(cdx, 1), dy=round(cdy, 1)), camera=", ".join(cam) or "fija / sin movimiento global claro"))
    lengths = np.array([s["seconds"] for s in shots_])
    summary = dict(fps=fps, width=info["width"], height=info["height"], frames=int(len(R)),
                   duration=round(len(R) / fps, 3), shots=len(shots_), cuts_per_min=round(len(shots_) / (len(R) / fps) * 60, 1),
                   shot_len_s=dict(mean=round(float(lengths.mean()), 2), median=round(float(np.median(lengths)), 2),
                                   min=round(float(lengths.min()), 2), max=round(float(lengths.max()), 2)),
                   dup_threshold=round(dup_thr, 2),
                   drawings_per_sec_overall=round(float((dup == 0).sum()) / (len(R) / fps), 1),
                   note="drawings_per_sec ~= fps -> animado en 1s (o cámara/efectos moviendo todo); ~fps/2 -> en 2s. "
                        "camera_px = movimiento global dominante (puede ser un personaje grande, verificar en la hoja).")
    np.savetxt(sdir / "motion.csv", R, delimiter=",", fmt=["%d", "%.3f", "%.3f", "%.4f", "%.2f", "%.2f", "%.3f", "%.3f"],
               header="frame,t,diff,hist_diff,dx,dy,conf,struct_diff", comments="")
    (sdir / "shots.json").write_text(json.dumps(dict(summary=summary, shots=shots_), indent=2, ensure_ascii=False), encoding="utf-8")
    motion_png(sdir / "motion.png", R, shots_, fps)
    if not quiet:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    return summary, shots_


def rate_hint(r, fps):
    if r > 0.88: return "en 1s (cada fotograma es nuevo)"
    if r > 0.72: return "casi todo en 1s" + (" (o 24 fps convertido a 30: 1 de cada 5 repetido)" if fps > 26 else "")
    if r > 0.58: return "mezcla de 1s y 2s"
    if r > 0.42: return "en 2s"
    if r > 0.28: return "en 3s"
    return "animación limitada / holds largos"


def motion_png(path, R, shots_, fps):
    W, H = 1200, 260
    img = np.full((H, W, 3), 22, np.uint8)
    n = len(R); d = R[:, 2]; top = max(5.0, float(np.percentile(d, 99)))
    xs = lambda k: int(k / max(1, n - 1) * (W - 1))
    for k in range(n):
        h = int(min(1, d[k] / top) * (H - 40))
        img[H - 20 - h:H - 20, xs(k)] = (90, 200, 255)
    for s in shots_:
        k = s["f_start"] - int(R[0, 0]); x = xs(k)
        img[0:H - 20, x] = (255, 80, 80)
        draw_text(img, min(W - 40, x + 2), 2, f"#{s['shot']}", 2, (255, 120, 120), None)
    for sec in range(0, int(n / fps) + 1, 5):
        x = xs(sec * fps); draw_text(img, min(W - 30, x), H - 16, f"{sec}s", 2, (200, 200, 200), None)
    write_image(path, img)


# ======================= frame collection helpers =======================
def collect(video, wanted, width, crop=None, info=None):
    """wanted: sorted iterable of frame indices -> {idx: rgb}"""
    wanted = sorted(set(int(w) for w in wanted))
    if not wanted:
        return {}
    info = info or probe(video)
    fps = info["fps"]
    s = max(0.0, wanted[0] / fps - 0.001)
    e = (wanted[-1] + 1.5) / fps
    res, ws = {}, set(wanted)
    base = int(round(s * fps))
    if crop:
        x, y, w, h = crop
        tw = width or w
        th = int(round(h * tw / w / 2)) * 2
        vf_full = [info["width"], info["height"]]
        # decode at full res then crop+scale in numpy (simple, exact)
        for i, t, f in stream_frames(video, vf_full[0], s, e):
            idx = base + i
            if idx in ws:
                c = f[y:y + h, x:x + w]
                if tw != w:
                    yi = (np.arange(th) * h / th).astype(int); xi = (np.arange(tw) * w / tw).astype(int)
                    c = c[yi][:, xi]
                res[idx] = c.copy()
            if idx > wanted[-1]: break
        return res
    for i, t, f in stream_frames(video, width, s, e):
        idx = base + i
        if idx in ws: res[idx] = f.copy()
        if idx > wanted[-1]: break
    return res


def label(img, idx, fps, scale=2):
    return draw_text(img, 3, 3, f"f{idx} {idx / fps:.2f}s", scale)


def tile(frames, cols, pad=4):
    h, w = frames[0].shape[:2]
    rows = (len(frames) + cols - 1) // cols
    img = np.full((rows * (h + pad) + pad, cols * (w + pad) + pad, 3), 40, np.uint8)
    for k, f in enumerate(frames):
        r, c = divmod(k, cols)
        img[pad + r * (h + pad):pad + r * (h + pad) + h, pad + c * (w + pad):pad + c * (w + pad) + w] = f
    return img


def sheet(out, f0, f1, step=1, cols=6, width=300, crop=None, name=None, info=None, video=None, sdir=None):
    if video is None:
        out, meta, video, info, sdir = ctx(out)
    idxs = list(range(int(f0), int(f1) + 1, max(1, int(step))))
    got = collect(video, idxs, width, crop, info)
    frames = [label(got[i].copy(), i, info["fps"]) for i in idxs if i in got]
    if not frames:
        print("no frames in range"); return None
    path = sdir / (name or f"sheet_f{f0:05d}-{f1:05d}_s{step}.jpg")
    write_image(path, tile(frames, min(cols, len(frames))))
    print(path)
    return path


# ======================= onion skin =======================
def onion(out, f0, f1, step=2, crop=None, width=540, name=None):
    out, meta, video, info, sdir = ctx(out)
    idxs = list(range(int(f0), int(f1) + 1, max(1, int(step))))
    got = collect(video, idxs, width, crop, info)
    fr = [got[i].astype(np.float32) for i in idxs if i in got]
    if not fr:
        print("no frames"); return
    # static background = per-pixel median; each frame contributes only what differs from it,
    # tinted from red (oldest) to cyan (newest), over a dimmed background. Works on light and dark scenes.
    n = len(fr)
    bg = np.median(np.stack(fr), axis=0)
    comp = bg * 0.35
    for k, f in enumerate(fr):
        u = k / max(1, n - 1)
        mask = np.abs(luma(f) - luma(bg)) > 14
        tint = np.array([255 * (1 - u), 90 + 60 * u, 255 * u], np.float32)
        a = 0.45 + 0.4 * u  # newer frames more opaque
        comp[mask] = comp[mask] * (1 - a) + (0.55 * f[mask] + 0.45 * tint) * a
    img = comp.clip(0, 255).astype(np.uint8)
    draw_text(img, 3, 3, f"f{f0}-{f1} /{step} rojo=antes cian=despues", 2)
    path = sdir / (name or f"onion_f{f0:05d}-{f1:05d}_s{step}.jpg")
    write_image(path, img); print(path)


def frames_cmd(out, f0, f1, step=1, crop=None):
    out, meta, video, info, sdir = ctx(out)
    d = sdir / "stills"; d.mkdir(exist_ok=True)
    idxs = list(range(int(f0), int(f1) + 1, max(1, int(step))))
    got = collect(video, idxs, info["width"] if not crop else None, crop, info)
    for i in idxs:
        if i in got:
            p = d / f"still_f{i:05d}_t{i / info['fps']:07.3f}s.jpg"; write_image(p, got[i], 2); print(p)


# ======================= tracking / spacing / physics =======================
def ncc_search(img, tpl, cx, cy, rad):
    th, tw = tpl.shape
    H, W = img.shape
    x0, y0 = int(cx - tw / 2 - rad), int(cy - th / 2 - rad)
    x0c, y0c = max(0, x0), max(0, y0)
    x1c, y1c = min(W, x0 + tw + 2 * rad), min(H, y0 + th + 2 * rad)
    reg = img[y0c:y1c, x0c:x1c]
    if reg.shape[0] < th or reg.shape[1] < tw:
        return cx, cy, 0.0
    win = np.lib.stride_tricks.sliding_window_view(reg, (th, tw))
    t = tpl - tpl.mean(); tn = np.sqrt((t * t).sum()) + 1e-6
    m = win.mean(axis=(2, 3), keepdims=True)
    wc = win - m
    num = (wc * t).sum(axis=(2, 3))
    den = np.sqrt((wc * wc).sum(axis=(2, 3))) * tn + 1e-6
    s = num / den
    yy, xx = np.unravel_index(np.argmax(s), s.shape)
    return x0c + xx + tw / 2, y0c + yy + th / 2, float(s[yy, xx])


EASES = {
    "lineal": lambda u: u,
    "ease-in (acelera)": lambda u: u ** 2,
    "ease-out (frena)": lambda u: 1 - (1 - u) ** 2,
    "ease-in-out": lambda u: u * u * (3 - 2 * u),
    "ease-in fuerte": lambda u: u ** 3,
    "ease-out fuerte": lambda u: 1 - (1 - u) ** 3,
}


def classify_ease(dist):
    if len(dist) < 4 or dist[-1] - dist[0] < 3:
        return None
    s = (dist - dist[0]) / (dist[-1] - dist[0]); u = np.linspace(0, 1, len(s))
    errs = {k: float(np.sqrt(((f(u) - s) ** 2).mean())) for k, f in EASES.items()}
    best = min(errs, key=errs.get)
    return dict(best=best, rms=round(errs[best], 3), all={k: round(v, 3) for k, v in errs.items()})


def track(out, f0, f1, box, search=48, scale_px=None, scale_unit="m", name=None):
    out, meta, video, info, sdir = ctx(out)
    fps = info["fps"]
    x, y, w, h = box
    TW = min(info["width"], 720)
    k = TW / info["width"]
    idxs = list(range(int(f0), int(f1) + 1))
    got = collect(video, idxs, TW, None, info)
    seq = [i for i in idxs if i in got]
    if not seq:
        sys.exit("no frames")
    g0 = luma(got[seq[0]].astype(np.float32))
    bx, by, bw, bh = int(x * k), int(y * k), max(8, int(w * k)), max(8, int(h * k))
    tpl0 = g0[by:by + bh, bx:bx + bw].copy(); tpl = tpl0.copy()
    cx, cy = bx + bw / 2, by + bh / 2
    pts = [(seq[0], cx, cy, 1.0)]
    vx = vy = 0.0
    rad = max(6, int(search * k))
    lost_at, misses = None, 0
    for i in seq[1:]:
        g = luma(got[i].astype(np.float32))
        nx, ny, sc = ncc_search(g, tpl, cx + vx, cy + vy, rad)  # predict with last velocity, fixed radius
        if sc < 0.45:
            ax, ay, s2 = ncc_search(g, tpl0, cx, cy, int(rad * 1.8))
            if s2 > sc: nx, ny, sc = ax, ay, s2
        if sc < 0.45:  # lost: keep predicted position, flag it, stop after 3 misses in a row
            misses += 1
            nx, ny = cx + vx * 0.5, cy + vy * 0.5
            if misses >= 3 and lost_at is None:
                lost_at = i
        else:
            misses = 0
        vx, vy = nx - cx, ny - cy
        cx, cy = nx, ny
        pts.append((i, cx, cy, sc))
        if lost_at is not None:
            break
        X0, Y0 = int(cx - bw / 2), int(cy - bh / 2)
        if sc > 0.6 and 0 <= X0 and 0 <= Y0 and X0 + bw <= g.shape[1] and Y0 + bh <= g.shape[0]:
            tpl = 0.6 * tpl0 + 0.4 * g[Y0:Y0 + bh, X0:X0 + bw]
    if lost_at is not None:  # drop the trailing low-confidence points
        while len(pts) > 2 and pts[-1][3] < 0.45: pts.pop()
    P = np.array([[i, i / fps, px / k, py / k, s] for i, px, py, s in pts])
    dxy = np.diff(P[:, 2:4], axis=0, prepend=P[:1, 2:4])
    spd = np.hypot(dxy[:, 0], dxy[:, 1])
    dist = np.cumsum(spd)
    # segments split at stops (speed minima below 15% of peak)
    peak = spd.max() if spd.max() > 0 else 1
    moving = spd > 0.15 * peak
    segs, cur = [], None
    for j, m in enumerate(moving):
        if m and cur is None: cur = j
        if not m and cur is not None:
            if j - cur >= 3: segs.append((cur, j))
            cur = None
    if cur is not None and len(P) - cur >= 3: segs.append((cur, len(P) - 1))
    seg_info = []
    for a, b in segs:
        a0 = max(0, a - 1)
        seg_info.append(dict(f_start=int(P[a0, 0]), f_end=int(P[b, 0]), frames=int(b - a0),
                             distance_px=round(float(dist[b] - dist[a0]), 1),
                             peak_speed_px_f=round(float(spd[a:b + 1].max()), 2),
                             ease=classify_ease(dist[a0:b + 1])))
    # vertical physics: parabola fit on y(t) (image y grows downward)
    t = P[:, 0] - P[0, 0]; yv = P[:, 3]
    phys = {}
    if len(P) >= 5:
        a2, a1, a0 = np.polyfit(t, yv, 2)
        resid = float(np.sqrt(((np.polyval([a2, a1, a0], t) - yv) ** 2).mean()))
        g_pf2 = 2 * a2
        phys = dict(parabola_fit_rms_px=round(resid, 2), accel_y_px_per_frame2=round(g_pf2, 3),
                    accel_y_px_per_s2=round(g_pf2 * fps * fps, 1),
                    reads_as="cae/acelera hacia abajo" if g_pf2 > 0.05 else "sube/desacelera" if g_pf2 < -0.05 else "sin aceleración vertical clara")
        if scale_px:
            phys[f"accel_y_{scale_unit}_per_s2"] = round(g_pf2 * fps * fps / scale_px, 2)
            if scale_unit == "m":
                phys["vs_earth_gravity"] = round(g_pf2 * fps * fps / scale_px / 9.81, 2)
        # ground contacts: local maxima of y (lowest screen points) -> bounce heights
        cont = [j for j in range(1, len(yv) - 1) if yv[j] >= yv[j - 1] and yv[j] > yv[j + 1] and (yv[j] - yv.min()) > 0.5 * (yv.max() - yv.min())]
        if len(cont) >= 2:
            apex = [float(yv[a:b].min()) for a, b in zip(cont[:-1], cont[1:])]
            hts = [round(float(yv[c] - ap), 1) for c, ap in zip(cont[1:], apex)]
            phys["contacts_frames"] = [int(P[c, 0]) for c in cont]
            phys["bounce_heights_px"] = hts
            if len(hts) >= 2 and hts[0] > 0:
                phys["restitution_height_ratio"] = [round(hts[j + 1] / hts[j], 2) for j in range(len(hts) - 1) if hts[j] > 0]
    res = dict(box=box, fps=fps, frames=len(P), tracked_until_frame=int(P[-1, 0]),
               lost_at_frame=lost_at, mean_score=round(float(P[:, 4].mean()), 2),
               low_confidence_frames=int((P[:, 4] < 0.45).sum()),
               hint=("tracking lost at frame %d (rotation/occlusion/motion blur): re-run from there with a new box" % lost_at) if lost_at else "ok", total_path_px=round(float(dist[-1]), 1),
               net_displacement_px=[round(float(P[-1, 2] - P[0, 2]), 1), round(float(P[-1, 3] - P[0, 3]), 1)],
               segments=seg_info, vertical_physics=phys,
               spacing_px_per_frame=[round(float(v), 1) for v in spd[1:]])
    nm = name or f"track_f{f0:05d}-{f1:05d}"
    np.savetxt(sdir / f"{nm}.csv", np.c_[P, spd], delimiter=",", fmt="%.3f", header="frame,t,x,y,score,speed_px_f", comments="")
    (sdir / f"{nm}.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    # spacing chart over the first frame
    base = got[seq[0]].copy()
    base = (base.astype(np.float32) * 0.45 + got[seq[-1]].astype(np.float32) * 0.25 + 255 * 0.3 * 0).clip(0, 255).astype(np.uint8)
    for j in range(1, len(pts)):
        draw_line(base, pts[j - 1][1], pts[j - 1][2], pts[j][1], pts[j][2], (255, 255, 255), 1)
    for j, (i, px, py, s) in enumerate(pts):
        col = (255, 60, 60) if s < 0.45 else (int(255 * (1 - j / max(1, len(pts) - 1))), 220, int(255 * j / max(1, len(pts) - 1)))
        draw_dot(base, px, py, 4 if j % 4 == 0 else 2, col)
        if j % 4 == 0: draw_text(base, int(px) + 6, int(py) - 6, f"{i}", 2, (255, 255, 0), None)
    draw_text(base, 3, 3, f"spacing f{f0}-{f1} box {x},{y},{w},{h}", 2)
    write_image(sdir / f"{nm}_spacing.jpg", base)
    # speed graph
    G = np.full((200, 900, 3), 22, np.uint8)
    top = max(1.0, float(spd.max()))
    for j, v in enumerate(spd):
        xx = int(j / max(1, len(spd) - 1) * 899); hh = int(v / top * 170)
        G[190 - hh:190, max(0, xx - 2):xx + 2] = (90, 200, 255)
    draw_text(G, 3, 3, f"speed px/frame max {top:.1f}", 2)
    write_image(sdir / f"{nm}_speed.png", G)
    print(json.dumps({k: v for k, v in res.items() if k != "spacing_px_per_frame"}, indent=2, ensure_ascii=False))


# ======================= palette / values =======================
def kmeans(X, k, it=12, seed=0):
    rng = np.random.default_rng(seed)
    C = X[rng.choice(len(X), k, replace=False)].astype(np.float32)
    for _ in range(it):
        d = ((X[:, None, :] - C[None]) ** 2).sum(-1); lab = d.argmin(1)
        for j in range(k):
            m = lab == j
            if m.any(): C[j] = X[m].mean(0)
    d = ((X[:, None, :] - C[None]) ** 2).sum(-1); lab = d.argmin(1)
    cnt = np.bincount(lab, minlength=k) / len(X)
    o = np.argsort(-cnt)
    return C[o], cnt[o]


def hsv_stats(X):
    X = X.astype(np.float32) / 255
    mx, mn = X.max(1), X.min(1)
    s = np.where(mx > 0, (mx - mn) / (mx + 1e-6), 0)
    r, g, b = X[:, 0], X[:, 1], X[:, 2]
    d = mx - mn + 1e-6
    hue = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    chroma = (s > 0.15) & (mx > 0.08)  # ignore greys and near-black
    warm = (chroma & ((hue < 65) | (hue >= 300))).mean()   # red-orange-yellow-magenta
    green = (chroma & (hue >= 65) & (hue < 160)).mean()
    cool = (chroma & (hue >= 160) & (hue < 300)).mean()    # cyan-blue-violet
    L = (0.299 * r + 0.587 * g + 0.114 * b) * 255
    return dict(luma_mean=round(float(L.mean()), 1), contrast_std=round(float(L.std()), 1),
                dark_pct=round(float((L < 64).mean() * 100), 1), light_pct=round(float((L > 192).mean() * 100), 1),
                saturation_mean=round(float(s.mean()), 2), warm_pct=round(float(warm * 100), 1),
                green_pct=round(float(green * 100), 1), cool_pct=round(float(cool * 100), 1))


def palette(out, shots_=None):
    out, meta, video, info, sdir = ctx(out)
    if shots_ is None:
        shots_ = json.loads((sdir / "shots.json").read_text(encoding="utf-8"))["shots"]
    want = {}
    for s in shots_:
        a, b = s["f_start"], s["f_end"]
        want[s["shot"]] = sorted({a + (b - a) // 4, (a + b) // 2, a + 3 * (b - a) // 4})
    got = collect(video, [i for v in want.values() for i in v], 160, None, info)
    rng = np.random.default_rng(1)
    allpx, per = [], []
    for s in shots_:
        px = np.concatenate([got[i].reshape(-1, 3) for i in want[s["shot"]] if i in got]) if any(i in got for i in want[s["shot"]]) else None
        if px is None: continue
        sub = px[rng.choice(len(px), min(4000, len(px)), replace=False)].astype(np.float32)
        allpx.append(sub[:1500])
        C, cnt = kmeans(sub, 6)
        per.append(dict(shot=s["shot"], colors=[dict(hex=hexc(c), pct=round(float(p) * 100, 1)) for c, p in zip(C, cnt)], **hsv_stats(sub)))
    X = np.concatenate(allpx)
    C, cnt = kmeans(X, 10, it=15)
    glob = dict(colors=[dict(hex=hexc(c), pct=round(float(p) * 100, 1)) for c, p in zip(C, cnt)], **hsv_stats(X))
    (sdir / "palette.json").write_text(json.dumps(dict(global_=glob, per_shot=per), indent=2, ensure_ascii=False), encoding="utf-8")
    # swatch image
    rows = 1 + len(per); RH = 34
    img = np.full((rows * RH + 8, 900, 3), 30, np.uint8)
    def strip(y, cols, tag):
        draw_text(img, 4, y + 10, tag, 2, (230, 230, 230), None)
        x = 70
        for c in cols:
            w = max(30, int(c["pct"] / 100 * 820))
            if x + w > 896: w = 896 - x
            if w <= 0: break
            rgb = tuple(int(c["hex"][k:k + 2], 16) for k in (1, 3, 5))
            img[y + 2:y + RH - 2, x:x + w] = rgb
            lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
            if w > 60: draw_text(img, x + 3, y + 10, c["hex"][1:], 2, (0, 0, 0) if lum > 128 else (255, 255, 255), None)
            x += w
    strip(4, glob["colors"], "all")
    for r, p in enumerate(per):
        strip(4 + (r + 1) * RH, p["colors"], f"#{p['shot']}")
    write_image(sdir / "palette.png", img)
    print(json.dumps(glob, indent=2))
    return glob


# ======================= audio =======================
def audio(out, shots_=None):
    out, meta, video, info, sdir = ctx(out)
    if not info["has_audio"]:
        print("no audio track"); return None
    SR = 22050
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    x = np.frombuffer(r.stdout, np.float32)
    if len(x) < SR:
        print("audio too short"); return None
    fps = info["fps"]
    hop, nfft = 512, 2048
    nfr = 1 + (len(x) - nfft) // hop
    idx = np.arange(nfft)[None] + hop * np.arange(nfr)[:, None]
    S = np.abs(np.fft.rfft(x[idx] * np.hanning(nfft)[None], axis=1))
    L = np.log1p(100 * S)
    flux = np.maximum(0, np.diff(L, axis=0)).sum(1); flux = np.r_[0, flux]
    flux = (flux - flux.min()) / (np.ptp(flux) + 1e-9)
    ht = hop / SR
    # onsets: adaptive peak picking
    w = int(0.5 / ht)
    on = []
    for k in range(1, len(flux) - 1):
        lo, hi = max(0, k - w), min(len(flux), k + w)
        if flux[k] == flux[max(0, k - 3):k + 4].max() and flux[k] > flux[lo:hi].mean() + 1.2 * flux[lo:hi].std() and flux[k] > 0.12:
            if not on or (k - on[-1]) * ht > 0.08: on.append(k)
    on_t = np.array(on) * ht
    # tempo by autocorrelation of onset envelope (60-180 bpm)
    env = flux - flux.mean()
    ac = np.correlate(env, env, "full")[len(env) - 1:]
    lags = np.arange(len(ac)) * ht
    m = (lags >= 60 / 180) & (lags <= 60 / 60)
    bpm = None; conf = 0.0
    if m.any():
        lag = lags[m][np.argmax(ac[m])]; bpm = round(60 / lag, 1)
        conf = round(float(ac[m].max() / (ac[0] + 1e-9)), 2)
    rms_t = np.sqrt((x[idx] ** 2).mean(1)); rms_db = 20 * np.log10(rms_t + 1e-6)
    res = dict(sr=SR, duration=round(len(x) / SR, 2), bpm_estimate=bpm, bpm_confidence=conf,
               onsets=len(on_t), onset_frames=[int(round(t * fps)) for t in on_t][:400],
               onset_times=[round(float(t), 3) for t in on_t][:400],
               loudness_db=dict(mean=round(float(rms_db.mean()), 1), p10=round(float(np.percentile(rms_db, 10)), 1),
                                p90=round(float(np.percentile(rms_db, 90)), 1)),
               loudest_moments_s=[round(float(t * ht), 2) for t in np.argsort(-rms_db)[:0]])
    # loudest moments: top peaks spaced by >=1s
    order = np.argsort(-rms_db); picks = []
    for k in order:
        if all(abs(k - p) * ht > 1.0 for p in picks): picks.append(k)
        if len(picks) >= 6: break
    res["loudest_moments_s"] = sorted(round(float(p * ht), 2) for p in picks)
    if shots_ is None and (sdir / "shots.json").exists():
        shots_ = json.loads((sdir / "shots.json").read_text(encoding="utf-8"))["shots"]
    if shots_ and len(on_t):
        cuts = np.array([s["t_start"] for s in shots_[1:]])
        if len(cuts):
            near = [float(np.abs(on_t - c).min()) for c in cuts]
            res["cuts_on_onset_pct"] = round(100 * float((np.array(near) <= 2.5 / fps).mean()), 1)
            res["cut_to_onset_offset_frames"] = [round(n * fps, 1) for n in near]
            # chance level: fraction of timeline within +-2.5 frames of an onset
            cover = min(1.0, len(on_t) * 5 / fps / res["duration"])
            res["chance_level_pct"] = round(100 * cover, 1)
    (sdir / "audio.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    # picture
    W, H = 1200, 220
    img = np.full((H, W, 3), 22, np.uint8)
    n = len(flux)
    for k in range(n):
        xx = int(k / max(1, n - 1) * (W - 1)); hh = int(flux[k] * (H - 50))
        img[H - 20 - hh:H - 20, xx] = (120, 255, 140)
    for t in on_t:
        xx = int(t / res["duration"] * (W - 1)); img[H - 30:H - 20, xx] = (255, 255, 0)
    if shots_:
        for s in shots_[1:]:
            xx = int(s["t_start"] / res["duration"] * (W - 1))
            if 0 <= xx < W: img[0:H - 20, xx] = (255, 80, 80)
    draw_text(img, 3, 3, f"onsets {len(on_t)} bpm {bpm}", 2)
    for sec in range(0, int(res["duration"]) + 1, 5):
        draw_text(img, min(W - 30, int(sec / res["duration"] * (W - 1))), H - 16, f"{sec}s", 2, (200, 200, 200), None)
    write_image(sdir / "audio.png", img)
    print(json.dumps({k: v for k, v in res.items() if k not in ("onset_frames", "onset_times", "cut_to_onset_offset_frames")}, indent=2))
    return res


# ======================= auto =======================
def auto(out, start=None, end=None):
    out_p, meta, video, info, sdir = ctx(out)
    summary, sh = shots(out, start, end, quiet=True)
    # one contact sheet per shot: every frame if short, else 18 evenly spaced (w 240)
    vertical = info["height"] > info["width"]
    tw = 200 if vertical else 300
    cols = 6 if vertical else 4
    want = {}
    for s in sh:
        n = s["frames"]
        k = min(n, 18)
        want[s["shot"]] = sorted({s["f_start"] + int(j * (n - 1) / max(1, k - 1)) for j in range(k)})
    got = collect(video, [i for v in want.values() for i in v], tw, None, info)
    sheets = []
    for s in sh:
        fr = [label(got[i].copy(), i, info["fps"]) for i in want[s["shot"]] if i in got]
        if not fr: continue
        p = sdir / f"shot{s['shot']:02d}_f{s['f_start']:05d}-{s['f_end']:05d}.jpg"
        write_image(p, tile(fr, min(cols, len(fr))))
        s["sheet"] = p.name; sheets.append(p.name)
        step = (s["frames"] - 1) / max(1, len(fr) - 1)
        s["sheet_step_frames"] = round(step, 2)
    # storyboard: one tile per shot (middle frame), labelled with shot number and duration
    board = []
    for s in sh:
        w_ = want[s["shot"]]; mid = w_[len(w_) // 2]
        if mid in got:
            t_ = got[mid].copy(); draw_text(t_, 3, 3, f"#{s['shot']} {s['seconds']:.1f}s f{mid}", 2); board.append(t_)
    if board:
        write_image(sdir / "storyboard.jpg", tile(board, 8 if vertical else 6))
    (sdir / "shots.json").write_text(json.dumps(dict(summary=summary, shots=sh), indent=2, ensure_ascii=False), encoding="utf-8")
    pal = palette(out, sh)
    au = audio(out, sh)
    result = dict(summary=summary, palette_global=pal["colors"][:6] if pal else None,
                  audio=({k: au[k] for k in ("bpm_estimate", "bpm_confidence", "onsets", "cuts_on_onset_pct", "chance_level_pct") if k in au} if au else None),
                  shots=[{k: s[k] for k in ("shot", "f_start", "f_end", "seconds", "drawings_per_sec", "on_twos_hint", "camera", "sheet")} for s in sh],
                  files=dict(dir=str(sdir), storyboard="storyboard.jpg", motion="motion.png", palette="palette.png", audio="audio.png" if au else None))
    (sdir / "auto.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(result, indent=2, ensure_ascii=False))


def parse_box(s):
    return [int(float(v)) for v in s.split(",")] if s else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["auto", "shots", "sheet", "onion", "frames", "track", "palette", "audio"])
    ap.add_argument("out")
    ap.add_argument("--start", type=float); ap.add_argument("--end", type=float)
    ap.add_argument("--from", dest="f0", type=int); ap.add_argument("--to", dest="f1", type=int)
    ap.add_argument("--step", type=int, default=None)
    ap.add_argument("--cols", type=int, default=6); ap.add_argument("--width", type=int, default=300)
    ap.add_argument("--crop"); ap.add_argument("--box"); ap.add_argument("--search", type=int, default=48)
    ap.add_argument("--scale-px", type=float); ap.add_argument("--scale-unit", default="m")
    ap.add_argument("--name")
    a = ap.parse_args()
    need = a.cmd in ("sheet", "onion", "frames", "track")
    if need and (a.f0 is None or a.f1 is None):
        sys.exit("--from and --to (frame numbers) are required")
    if a.cmd == "auto": auto(a.out, a.start, a.end)
    elif a.cmd == "shots": shots(a.out, a.start, a.end)
    elif a.cmd == "sheet": sheet(a.out, a.f0, a.f1, a.step or 1, a.cols, a.width, parse_box(a.crop), a.name)
    elif a.cmd == "onion": onion(a.out, a.f0, a.f1, a.step or 2, parse_box(a.crop), name=a.name)
    elif a.cmd == "frames": frames_cmd(a.out, a.f0, a.f1, a.step or 1, parse_box(a.crop))
    elif a.cmd == "track":
        if not a.box: sys.exit("--box x,y,w,h required")
        track(a.out, a.f0, a.f1, parse_box(a.box), a.search, a.scale_px, a.scale_unit, a.name)
    elif a.cmd == "palette": palette(a.out)
    elif a.cmd == "audio": audio(a.out)


if __name__ == "__main__":
    main()
