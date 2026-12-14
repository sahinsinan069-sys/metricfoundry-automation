"""JSON tabanlı genel video üretim motoru (Pillow + FFmpeg).

Yeni içerik = yeni JSON senaryo; yeni Python dosyası gerekmez. Çıktı bir 'paket' klasörüdür:
video.mp4, subtitles.srt, script.txt, scenario.json (çözümlenmiş süreler), render_manifest.json,
metadata.json (senaryodaki 'metadata' bloğundan), package.json.
Seslendirme sentezi bu motorun işi değildir: sahnede 'audio' dosyası verilirse kullanılır,
verilmezse sessiz parça yazılır (Kokoro entegrasyonu ayrı adımdır, bkz. MODULE_STATUS.md).
"""
import argparse, json, math, os, re, subprocess, sys, tempfile
from PIL import Image, ImageDraw, ImageFont
from quality_policy import sha256_file, save_json

SCENE_TYPES = {"title", "bullets", "flow", "bar_chart", "cycle", "callout"}
CAMERA_MOVES = {"static", "zoom_in", "zoom_out", "pan_left", "pan_right"}
SIZES = {"short": (1080, 1920), "long": (1920, 1080)}
THEME = {"bg": "#26364d", "fg": "#e8eefc", "accent": "#4cc9f0", "muted": "#7a8aa8"}


def validate_scenario(sc):
    """-> (hatalar, uyarılar)"""
    E, W = [], []
    if not isinstance(sc, dict):
        return ["senaryo nesne değil"], W
    if sc.get("schema_version") != 1:
        E.append("schema_version 1 olmalı")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", str(sc.get("video_id", ""))):
        E.append("video_id [A-Za-z0-9_-]+ olmalı")
    if sc.get("format") not in SIZES:
        E.append("format short|long olmalı")
    if not isinstance(sc.get("fps", 30), int) or not 5 <= sc.get("fps", 30) <= 60:
        E.append("fps 5..60 tamsayı olmalı")
    scenes = sc.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        return E + ["scenes boş"], W
    ids, total = set(), 0.0
    for i, s in enumerate(scenes):
        p = f"scenes[{i}]"
        if not isinstance(s, dict):
            E.append(f"{p}: nesne değil"); continue
        if not s.get("id") or s["id"] in ids:
            E.append(f"{p}: id boş veya tekrar")
        ids.add(s.get("id"))
        if s.get("type") not in SCENE_TYPES:
            E.append(f"{p}: bilinmeyen type")
        d = s.get("duration", 0)
        if not isinstance(d, (int, float)) or not 0.5 <= d <= 120:
            E.append(f"{p}: duration 0.5..120")
        else:
            total += d
        cam = s.get("camera", {})
        if cam.get("move", "static") not in CAMERA_MOVES or not 0 <= cam.get("amount", 0.05) <= 0.3:
            E.append(f"{p}: camera geçersiz")
        data, t = s.get("data", {}), s.get("type")
        if t in ("title", "callout") and not isinstance(data.get("title" if t == "title" else "text"), str):
            E.append(f"{p}: data eksik")
        if t == "bullets" and not (isinstance(data.get("items"), list) and 1 <= len(data["items"]) <= 8):
            E.append(f"{p}: items 1..8")
        if t in ("flow", "cycle") and not (isinstance(data.get("nodes"), list) and 2 <= len(data["nodes"]) <= 8):
            E.append(f"{p}: nodes 2..8")
        if t == "bar_chart":
            l, v = data.get("labels", []), data.get("values", [])
            if not (1 <= len(l) <= 8 and len(l) == len(v) and all(isinstance(x, (int, float)) for x in v)):
                E.append(f"{p}: labels/values uyumsuz")
    if sc.get("format") == "short" and total > 180:
        W.append(f"short toplam {total:.0f}s > 180s")
    if sc.get("format") == "long" and not 480 <= total <= 720:
        W.append(f"long toplam {total:.0f}s hedef 480–720s dışında")
    return E, W


def load_font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def wrap(draw, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=font) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    return lines + ([cur] if cur else [])


def draw_scene(s, W, H, th=THEME):
    img = Image.new("RGB", (W, H), th["bg"])
    d = ImageDraw.Draw(img)
    u = min(W, H) / 100.0
    big, mid, small = load_font(int(6 * u)), load_font(int(4 * u)), load_font(int(3 * u))
    d.rectangle([0, 0, W, int(1.2 * u)], fill=th["accent"])
    data, t, els = s.get("data", {}), s["type"], []

    def centered(text, font, y, fill):
        for ln in wrap(d, text, font, W * 0.85):
            w = d.textlength(ln, font=font)
            d.text(((W - w) / 2, y), ln, font=font, fill=fill)
            y += font.size * 1.25
        return y

    if t == "title":
        y = centered(data["title"], big, H * 0.38, th["fg"]); els.append("title")
        if data.get("subtitle"):
            centered(data["subtitle"], mid, y + 2 * u, th["muted"]); els.append("subtitle")
    elif t == "callout":
        d.rounded_rectangle([W * 0.07, H * 0.3, W * 0.93, H * 0.7], radius=int(2 * u), outline=th["accent"], width=int(0.6 * u))
        centered(data["text"], mid, H * 0.4, th["fg"]); els.append("callout")
    elif t == "bullets":
        y = centered(data.get("title", ""), big, H * 0.12, th["accent"]) + 3 * u
        for it in data["items"]:
            for k, ln in enumerate(wrap(d, it, mid, W * 0.8)):
                d.text((W * 0.1 + (0 if k == 0 else 3 * u), y), ("• " if k == 0 else "") + ln, font=mid, fill=th["fg"])
                y += mid.size * 1.3
            y += mid.size * 0.4
        els.append(f"bullets:{len(data['items'])}")
    elif t == "flow":
        n, vertical = len(data["nodes"]), H >= W
        bw, bh = (W * 0.6, H * 0.08) if vertical else (W * 0.16, H * 0.2)
        for i, name in enumerate(data["nodes"]):
            if vertical:
                x, y = (W - bw) / 2, H * 0.12 + i * (H * 0.76 / n)
            else:
                x, y = W * 0.05 + i * (W * 0.9 / n), (H - bh) / 2
            d.rounded_rectangle([x, y, x + bw, y + bh], radius=int(u), outline=th["accent"], width=int(0.5 * u))
            tw = d.textlength(name, font=small)
            d.text((x + (bw - tw) / 2, y + (bh - small.size) / 2), name, font=small, fill=th["fg"])
            if i < n - 1:
                if vertical:
                    ax, ay = W / 2, y + bh; d.line([ax, ay, ax, ay + H * 0.76 / n - bh], fill=th["muted"], width=int(0.4 * u))
                else:
                    ax, ay = x + bw, H / 2; d.line([ax, ay, ax + W * 0.9 / n - bw, ay], fill=th["muted"], width=int(0.4 * u))
        els.append(f"flow:{n}")
    elif t == "cycle":
        n, cx, cy, r = len(data["nodes"]), W / 2, H / 2, min(W, H) * 0.32
        pts = [(cx + r * math.cos(2 * math.pi * i / n - math.pi / 2), cy + r * math.sin(2 * math.pi * i / n - math.pi / 2)) for i in range(n)]
        for i, (x, y) in enumerate(pts):
            nx, ny = pts[(i + 1) % n]; d.line([x, y, nx, ny], fill=th["muted"], width=int(0.4 * u))
        for (x, y), name in zip(pts, data["nodes"]):
            tw = d.textlength(name, font=small); pad = 1.5 * u
            d.rounded_rectangle([x - tw / 2 - pad, y - small.size, x + tw / 2 + pad, y + small.size], radius=int(u), fill=th["bg"], outline=th["accent"], width=int(0.4 * u))
            d.text((x - tw / 2, y - small.size / 2), name, font=small, fill=th["fg"])
        els.append(f"cycle:{n}")
    elif t == "bar_chart":
        vals, labs = data["values"], data["labels"]; mx = max(max(vals), 1e-9)
        base, n = H * 0.8, len(vals); bw = W * 0.8 / n
        for i, (v, l) in enumerate(zip(vals, labs)):
            x = W * 0.1 + i * bw; hgt = (v / mx) * H * 0.55
            d.rectangle([x + bw * 0.1, base - hgt, x + bw * 0.9, base], fill=th["accent"])
            tw = d.textlength(l, font=small); d.text((x + (bw - tw) / 2, base + u), l, font=small, fill=th["fg"])
        els.append(f"bar_chart:{n}")
    return img, els


def camera_frame(img, move, amount, p):
    W, H = img.size
    z = {"zoom_in": 1 + amount * p, "zoom_out": 1 + amount * (1 - p)}.get(move, 1 + (amount if move.startswith("pan") else 0))
    shift = (amount * W) * (p - 0.5) * (1 if move == "pan_right" else -1 if move == "pan_left" else 0)
    cw, ch = W / z, H / z
    cx = min(max(W / 2 + shift, cw / 2), W - cw / 2)
    cy = H / 2
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return img if z == 1 and shift == 0 else img.resize((W, H), Image.BILINEAR, box=box)


def srt_time(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def make_cues(scenes, max_words=7):
    cues, t = [], 0.0
    for s in scenes:
        words = s.get("narration", "").split()
        if words:
            chunks = [words[i:i + max_words] for i in range(0, len(words), max_words)]
            span, tot, cur = max(s["duration"] - 0.1, 0.3), len(words), t + 0.05
            for ch in chunks:
                dur = span * len(ch) / tot
                cues.append((cur, cur + dur, " ".join(ch))); cur += dur
        t += s["duration"]
    return "\n\n".join(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{x}" for i, (a, b, x) in enumerate(cues, 1)) + "\n"


def _run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, **kw)
    if r.returncode:
        raise RuntimeError(f"{cmd[0]} hata: {r.stderr[-400:]!r}")
    return r


def probe_audio(path):
    r = _run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", path], text=True)
    return float(r.stdout.strip())


def build_audio(scenes, audio_dir, workdir):
    segs = []
    for i, s in enumerate(scenes):
        out = os.path.join(workdir, f"seg{i}.wav")
        if s.get("audio"):
            _run(["ffmpeg", "-y", "-i", os.path.join(audio_dir, s["audio"]), "-af", "apad", "-t", f"{s['duration']}", "-ar", "44100", "-ac", "2", out])
        else:
            _run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-t", f"{s['duration']}", out])
        segs.append(out)
    lst = os.path.join(workdir, "list.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in segs))
    out = os.path.join(workdir, "audio.wav")
    _run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out])
    return out


def render(scenario, out_dir, size=None, audio_dir=None):
    errs, warns = validate_scenario(scenario)
    if errs:
        raise ValueError("geçersiz senaryo: " + "; ".join(errs))
    W, H = size or SIZES[scenario["format"]]
    W, H = W - W % 2, H - H % 2
    fps = scenario.get("fps", 30)
    os.makedirs(out_dir, exist_ok=True)
    scenes = json.loads(json.dumps(scenario["scenes"]))
    for s in scenes:  # ses varsa süre sesten gelir
        if s.get("audio") and audio_dir:
            s["duration"] = round(probe_audio(os.path.join(audio_dir, s["audio"])) + 0.3, 3)
    total = sum(s["duration"] for s in scenes)
    video = os.path.join(out_dir, "video.mp4")
    with tempfile.TemporaryDirectory() as wd:
        audio = build_audio(scenes, audio_dir or "", wd)
        enc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
                                "-i", "-", "-i", audio, "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "23",
                                "-c:a", "aac", "-t", f"{total}", video], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        manifest_scenes, t = [], 0.0
        try:
            for s in scenes:
                img, els = draw_scene(s, W, H, dict(THEME, **scenario.get("theme", {})))
                cam, n = s.get("camera", {}), max(1, int(round(s["duration"] * fps)))
                for k in range(n):
                    frame = camera_frame(img, cam.get("move", "static"), cam.get("amount", 0.05), k / max(n - 1, 1)).copy()
                    # Visible scene progress, independent of camera motion.
                    progress = ImageDraw.Draw(frame)
                    h = max(4, H // 100)
                    progress.rectangle((0, H-h, W-1, H-1), fill="#51647c")
                    progress.rectangle((0, H-h, int((W-1)*(k+1)/n), H-1), fill="#4cc9f0")
                    enc.stdin.write(frame.tobytes())
                manifest_scenes.append({"id": s["id"], "type": s["type"], "start": round(t, 3), "end": round(t + s["duration"], 3),
                                        "camera": cam.get("move", "static"), "elements": els})
                t += s["duration"]
            enc.stdin.close()
        finally:
            err = enc.stderr.read(); enc.wait()
        if enc.returncode:
            raise RuntimeError(f"ffmpeg kodlama hatası: {err[-400:]!r}")
    script = "\n".join(s.get("narration", "") for s in scenes if s.get("narration")) + "\n"
    open(os.path.join(out_dir, "script.txt"), "w", encoding="utf-8").write(script)
    open(os.path.join(out_dir, "subtitles.srt"), "w", encoding="utf-8").write(make_cues(scenes))
    resolved = dict(scenario, scenes=scenes)
    save_json(resolved, os.path.join(out_dir, "scenario.json"))
    save_json(dict(scenario.get("metadata", {}), format=scenario["format"], duration_s=round(total, 2)), os.path.join(out_dir, "metadata.json"))
    vsha = sha256_file(video)
    save_json({"video_sha256": vsha, "size": [W, H], "fps": fps, "duration": round(total, 3), "scenes": manifest_scenes,
               "renderer": "render_generic/1"}, os.path.join(out_dir, "render_manifest.json"))
    save_json({"video_id": scenario["video_id"], "files": {"video": "video.mp4", "subtitles": "subtitles.srt", "script": "script.txt",
               "metadata": "metadata.json", "scenario": "scenario.json", "render_manifest": "render_manifest.json"}},
              os.path.join(out_dir, "package.json"))
    return {"out_dir": out_dir, "warnings": warns, "video_sha256": vsha, "duration": total}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("scenario"); p.add_argument("--out", required=True)
    p.add_argument("--audio-dir"); p.add_argument("--size", help="WxH (önizleme/test)")
    a = p.parse_args(argv)
    size = tuple(int(x) for x in a.size.split("x")) if a.size else None
    r = render(json.load(open(a.scenario, encoding="utf-8")), a.out, size, a.audio_dir)
    print(json.dumps(r, ensure_ascii=False)); return 0


if __name__ == "__main__":
    sys.exit(main())
