"""analizar-video v2 — extraction core.
SOURCE (YouTube / TikTok / Instagram URL, or a local video file) -> video, transcript (+ word timings),
keyframes with exact frame number + time, metadata.json. Claude writes the report / study from it.

usage: analizar.py SOURCE [--mode entender|estudiar] [--out-dir DIR] [--quality 480|720|1080|best]
                          [--force-whisper] [--model tiny|base|small|medium|large-v3] [--language es]
                          [--scene 0.3] [--max-frames N] [--no-frames] [--no-transcript] [--start S] [--end S]
                          [--cleanup] [--cookies-from-browser BROWSER | --cookies FILE]
--mode estudiar: defaults to --quality 1080 and --max-frames 40, keeps the video, and then runs
                 `estudio.py auto` (shots, drawing rate, camera, palette, audio, one contact sheet per shot).
env: ANALIZAR_OUTPUT (default ./analizar-video-output), ANALIZAR_YTDLP (yt-dlp command)
Prints one JSON object (metadata + paths + timings) as the last stdout block.
"""
import argparse, gc, glob, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from av_util import run, probe  # noqa: E402

T = {}
YTDLP = None


def fmt_for(platform, q):
    if q == "best":
        return "bv*+ba/b"
    h = int(q)
    return {
        "youtube": f"bv*[height<={h}][ext=mp4]+ba/bv*[height<={h}]+ba/b[height<={h}]/worst",
        # IG DASH video-only starts at 1280p; progressive mp4 reports height=None
        "instagram": f"b[height<={h}][ext=mp4]/bv*[height<={h}]+ba/b[ext=mp4]/worst*[vcodec!=none]",
        # TikTok is vertical: limit the short side (width)
        "tiktok": f"b[width<={h}]/bv*[width<={h}]+ba/b/worst*[vcodec!=none]",
    }.get(platform, f"bv*[height<={h}]+ba/b[height<={h}]/b")


class timed:
    def __init__(s, name): s.name = name
    def __enter__(s): s.t = time.time()
    def __exit__(s, *a):
        T[s.name] = round(time.time() - s.t, 1)
        print(f"[{s.name}] {T[s.name]}s", flush=True)


def find_ytdlp():
    env = os.environ.get("ANALIZAR_YTDLP")
    if env:
        return env.split()
    if run([sys.executable, "-m", "yt_dlp", "--version"]).returncode == 0:
        return [sys.executable, "-m", "yt_dlp"]
    exe = shutil.which("yt-dlp")
    if exe:
        return [exe]
    for d in (Path(sys.executable).parent, Path(__file__).resolve().parent.parent / ".venv" / "Scripts"):
        for n in ("yt-dlp.exe", "yt-dlp"):
            if (d / n).exists():
                return [str(d / n)]
    sys.exit("yt-dlp not found: pip install yt-dlp in this python, put yt-dlp on PATH, or set ANALIZAR_YTDLP")


def platform_of(d):
    k = (d.get("extractor_key") or d.get("extractor") or "").lower()
    for p in ("youtube", "tiktok", "instagram"):
        if p in k:
            return p
    return "other"


def hms(s):
    h, m, sec = s.replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(sec)


def parse_vtt(path):
    """-> [(start_seconds, text)] with auto-caption rolling repeats collapsed."""
    cues, t, last = [], 0.0, ""
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if "-->" in line:
            t = hms(line.split("-->")[0].strip().split()[0]); continue
        if line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")) or not line.strip():
            continue
        line = re.sub(r"<[^>]+>", "", line).strip()
        if line and line != last:
            cues.append((t, line)); last = line
    return cues


def get_subs(url, d, out, cookie_args, language=None):
    lang = d.get("language") or language
    manual = d.get("subtitles") or {}
    auto = d.get("automatic_captions") or {}
    if lang:
        base = lang.split("-")[0]  # es-US -> es ; YouTube keys are es-orig / es
        cand = [l for l in manual if l.split("-")[0] == base] or \
               [l for l in auto if l.startswith(base) and l.endswith("-orig")] or \
               [l for l in auto if l.split("-")[0] == base]
    else:  # language unknown: use a track only if it is unambiguous, never guess
        orig = [l for l in auto if l.endswith("-orig")]
        cand = list(manual) if len(manual) == 1 else [] if manual else orig if len(orig) == 1 else []
        if not cand and (len(manual) > 1 or len(orig) > 1):
            print("language unknown and multiple caption languages", sorted(manual) or sorted(orig),
                  "-> falling back to Whisper (use --language XX to pick captions)")
    print("lang", repr(lang), "-> sub candidates", cand)
    if not cand:
        return None, None
    l = cand[0]
    src = "manual-subs" if l in manual else "auto-captions"
    for f in glob.glob(str(out / "subs*")): os.remove(f)
    run(YTDLP + cookie_args + ["--skip-download", "--write-subs" if l in manual else "--write-auto-subs",
                               "--sub-langs", l, "--sub-format", "vtt", "-o", str(out / "subs"), url])
    files = glob.glob(str(out / "subs*.vtt"))
    return (parse_vtt(files[0]), f"{src}:{l}") if files else (None, None)


def cuda_usable():
    try:
        import ctranslate2
        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


def extract_audio(video, out):
    audio = out / "audio.mp3"
    run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-q:a", "5", str(audio)])
    return audio if audio.exists() else None


def transcribe(audio, out, model_name, language, start, end):
    if start or end:
        cut = out / "audio_range.mp3"
        run(["ffmpeg", "-y", "-v", "error", "-ss", str(start or 0)] + (["-to", str(end)] if end else []) +
            ["-i", str(audio), str(cut)])
        audio = cut
    from faster_whisper import WhisperModel
    m = segs = info = None
    dev = "cpu"
    kw = dict(vad_filter=True, language=language, word_timestamps=True)
    if cuda_usable():
        try:
            m = WhisperModel(model_name, device="cuda", compute_type="int8_float16"); dev = "cuda"
            segs, info = m.transcribe(str(audio), **kw); segs = list(segs)
        except Exception as e:  # e.g. cublas64_12.dll missing -> CPU
            print("cuda failed, cpu fallback:", str(e)[:120])
            m = None; gc.collect(); dev = "cpu"
    if dev == "cpu":
        m = WhisperModel(model_name, device="cpu", compute_type="int8")
        segs, info = m.transcribe(str(audio), **kw); segs = list(segs)
    off = start or 0
    cues = [(s.start + off, s.text.strip()) for s in segs]
    words = [dict(t=round(w.start + off, 3), end=round(w.end + off, 3), w=w.word.strip(), p=round(w.probability, 2))
             for s in segs for w in (s.words or [])]
    return cues, words, f"whisper:{model_name}:{dev}:lang={info.language}:p={info.language_probability:.2f}"


def keyframes(video, out, scene, max_frames, info, start, end):
    """Scene-change keyframes (fallback: fixed interval), named frame_NNN_fFFFFF_tSSS.SSSs.jpg."""
    fdir = out / "frames"
    shutil.rmtree(fdir, ignore_errors=True); fdir.mkdir()
    fps = info["fps"]
    rng = (["-ss", str(start)] if start else []) + (["-to", str(end)] if end else [])
    off = start or 0
    with timed("frames_scene"):
        r = run(["ffmpeg", "-y"] + rng + ["-i", str(video), "-vf", f"select='gt(scene,{scene})',showinfo,scale=640:-2",
                 "-vsync", "vfr", "-q:v", "3", str(fdir / "scene_%03d.jpg")])
        times = [float(x) + off for x in re.findall(r"pts_time:([\d.]+)", r.stderr)]
    files = sorted(fdir.glob("scene_*.jpg"))
    span = (end or info["duration"] or 0) - off
    if len(files) < 4 and span > 0:  # too sparse -> fixed interval
        iv = max(span / max_frames, 0.5)
        for f in files: f.unlink()
        with timed("frames_interval"):
            run(["ffmpeg", "-y"] + rng + ["-i", str(video), "-vf", f"fps=1/{iv:.3f},scale=640:-2", "-q:v", "3",
                                         str(fdir / "iv_%03d.jpg")])
        files = sorted(fdir.glob("iv_*.jpg")); times = [off + (i + 0.5) * iv for i in range(len(files))]
    pairs = [(f, t) for f, t in zip(files, times)]
    for f in files[len(times):]: f.unlink()  # never invent timestamps
    if len(pairs) > max_frames:
        keep = {pairs[int(i * len(pairs) / max_frames)][0] for i in range(max_frames)}
        for f, _ in pairs:
            if f not in keep: f.unlink()
        pairs = [p for p in pairs if p[0] in keep]
    res = []
    for i, (f, t) in enumerate(pairs):
        new = f.with_name(f"frame_{i + 1:03d}_f{int(round(t * fps)):05d}_t{t:07.3f}s.jpg")
        f.rename(new); res.append(new.name)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="URL or local video file")
    ap.add_argument("--mode", choices=["entender", "estudiar"], default="entender")
    ap.add_argument("--out-dir", default=os.environ.get("ANALIZAR_OUTPUT", "./analizar-video-output"))
    ap.add_argument("--quality", default=None, choices=["480", "720", "1080", "best"])
    ap.add_argument("--force-whisper", action="store_true")
    ap.add_argument("--model", default="small", choices=["tiny", "base", "small", "medium", "large-v3"])
    ap.add_argument("--language", default=None)
    ap.add_argument("--scene", type=float, default=0.3)
    ap.add_argument("--max-frames", type=int, default=None)
    ap.add_argument("--no-frames", action="store_true")
    ap.add_argument("--no-transcript", action="store_true")
    ap.add_argument("--start", type=float, default=None)
    ap.add_argument("--end", type=float, default=None)
    ap.add_argument("--cleanup", action="store_true", help="delete video/audio after processing (not in estudiar)")
    ap.add_argument("--cookies-from-browser", default=None)
    ap.add_argument("--cookies", default=None)
    a = ap.parse_args()
    study = a.mode == "estudiar"
    q = a.quality or ("1080" if study else "480")
    max_frames = a.max_frames or (40 if study else 24)
    cookie_args = (["--cookies-from-browser", a.cookies_from_browser] if a.cookies_from_browser else []) + \
                  (["--cookies", a.cookies] if a.cookies else [])

    local = Path(a.source).expanduser()
    if local.exists():
        d = {"id": re.sub(r"[^\w-]+", "-", local.stem)[:60], "title": local.stem, "webpage_url": str(local.resolve())}
        platform, vid_id = "local", "local-" + d["id"]
    else:
        global YTDLP
        YTDLP = find_ytdlp()
        with timed("metadata"):
            r = run(YTDLP + cookie_args + ["--skip-download", "-J", "--no-playlist", a.source])
            try:
                d = json.loads(r.stdout) if r.stdout.strip() else None
            except ValueError:
                d = None
            if r.returncode != 0 or not isinstance(d, dict) or "id" not in d:
                errs = [l for l in r.stderr.splitlines() if l.startswith("ERROR")]
                sys.exit("metadata failed: " + ("\n".join(errs)[-800:] or r.stderr.strip()[-800:]
                                                or "yt-dlp returned no video info for this URL"))
        platform = platform_of(d)
        vid_id = d["id"] if platform in ("youtube", "other") else f"{platform}-{d['id']}"
    out = Path(a.out_dir).resolve() / vid_id
    out.mkdir(parents=True, exist_ok=True)

    # ---- video (needed for frames, audio and study) ----
    if platform == "local":
        video = local.resolve()
    else:
        for f in glob.glob(str(out / "video.*")): os.remove(f)
        with timed("video_download"):
            run(YTDLP + cookie_args + ["-f", fmt_for(platform, q), "--merge-output-format", "mp4",
                                       "-o", str(out / "video.%(ext)s"), a.source])
        c = [p for p in glob.glob(str(out / "video.*")) if not p.endswith(".part")]
        if not c:
            sys.exit("video download failed (private/login-gated, removed, or yt-dlp outdated)")
        video = Path(c[0])
    info = probe(video)
    print("video", info)

    # ---- transcript ----
    cues, words, method = [], [], "skipped"
    audio = None
    if info["has_audio"]:
        with timed("audio_extract"): audio = extract_audio(video, out)
    if not a.no_transcript and audio:
        if not a.force_whisper and platform == "youtube":
            with timed("subs"): cues, method = get_subs(a.source, d, out, cookie_args, a.language)
            cues = cues or []
            if cues and (a.start or a.end):
                cues = [c for c in cues if (a.start or 0) <= c[0] <= (a.end or 1e12)]
        if not cues:
            with timed("transcribe"):
                cues, words, method = transcribe(audio, out, a.model, a.language, a.start, a.end)
    elif not audio:
        method = "no-audio-track"
    text = " ".join(t for _, t in cues)
    no_speech = not text.strip()
    if no_speech:
        print("no speech detected: transcript empty (silent / music-only); rely on frames, title, description")
    (out / "transcript.txt").write_text(text, encoding="utf-8")
    (out / "transcript_timed.txt").write_text("\n".join(f"[{t:8.2f}] {x}" for t, x in cues), encoding="utf-8")
    if words:
        (out / "words.json").write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")

    duration = d.get("duration") or info["duration"]
    info["duration"] = info["duration"] or duration
    names = [] if a.no_frames else keyframes(video, out, a.scene, max_frames, info, a.start, a.end)

    meta = {k: d.get(k) for k in ("id", "title", "channel", "uploader", "language", "upload_date", "webpage_url",
                                  "view_count", "like_count")}
    meta.update(platform=platform, mode=a.mode, duration=duration, video=dict(info, path=str(video)),
                description=(d.get("description") or "")[:2000], transcript_method=method,
                transcript_chars=len(text), no_speech=no_speech, range=[a.start, a.end],
                frames=names, output_dir=str(out), timings_s=T)
    (out / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")

    if study:
        with timed("estudio_auto"):
            r = subprocess.run([sys.executable, str(Path(__file__).resolve().parent / "estudio.py"), "auto", str(out)]
                               + (["--start", str(a.start)] if a.start else []) + (["--end", str(a.end)] if a.end else []),
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
            print(r.stdout[-3000:], r.stderr[-1500:])
        meta["timings_s"] = T
        (out / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    elif a.cleanup and platform != "local":
        for pat in ("video.*", "audio.*", "audio_range.*"):
            for f in out.glob(pat): f.unlink()
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
