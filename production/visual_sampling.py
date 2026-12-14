"""Görsel bütünlük + sahne örnekleme + render-manifest tutarlılığı.

KAPSAM: siyah/boş kare, sahne başına örnekleme, süre ve sahne zamanlaması, manifestteki
görsel öğelerin senaryoyla uyumu. 'Görüntü anlatımı doğru anlatıyor mu' sorusunu piksellerden
yanıtlamaz; manifesti olmayan video (eski renderer) için NOT_RUN döner -> human_review gerekir.
"""
import subprocess
from quality_policy import make_result, finding, PASSED, FAILED, NOT_RUN, CRITICAL, MAJOR, MINOR

CHECKER = "visual_sampling"
FW, FH = 64, 36


def probe_duration(video, ffprobe="ffprobe"):
    out = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", video], capture_output=True, text=True, timeout=60)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return None


def extract_gray_frame(video, t, ffmpeg="ffmpeg"):
    p = subprocess.run([ffmpeg, "-v", "error", "-ss", f"{t:.3f}", "-i", video, "-frames:v", "1",
                        "-vf", f"scale={FW}:{FH}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                       capture_output=True, timeout=120)
    return p.stdout if len(p.stdout) == FW * FH else None


def frame_stats(buf):
    n = len(buf)
    mean = sum(buf) / n
    std = (sum((b - mean) ** 2 for b in buf) / n) ** 0.5
    edge = sum(abs(buf[i] - buf[i + 1]) for i in range(n - 1)) / n
    return {"mean": round(mean, 2), "std": round(std, 2), "edge": round(edge, 2)}


def mean_abs_diff(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def scene_windows(scenario):
    t, out = 0.0, []
    for s in scenario["scenes"]:
        out.append((s["id"], t, t + float(s["duration"])))
        t += float(s["duration"])
    return out


def check(video, scenario, manifest, video_sha256=None, frame_provider=None, duration_provider=None):
    fp = frame_provider or extract_gray_frame
    dp = duration_provider or probe_duration
    if manifest is None or scenario is None:
        return make_result(CHECKER, NOT_RUN, {"reason": "render_manifest/senaryo yok"},
                           [finding(MINOR, "NO_MANIFEST", "görsel-anlatım uyumu doğrulanamaz; human_review gerekir")])
    F = []
    if video_sha256 and manifest.get("video_sha256") != video_sha256:
        F.append(finding(CRITICAL, "MANIFEST_VIDEO_MISMATCH", "manifest başka bir video için üretilmiş"))
    wins = scene_windows(scenario)
    msc = manifest.get("scenes", [])
    if [w[0] for w in wins] != [m.get("id") for m in msc]:
        F.append(finding(CRITICAL, "SCENE_ID_MISMATCH", "manifest sahneleri senaryoyla uyuşmuyor"))
    else:
        for (sid, a, b), m, s in zip(wins, msc, scenario["scenes"]):
            if abs(m.get("start", -9) - a) > 0.05 or abs(m.get("end", -9) - b) > 0.05:
                F.append(finding(MAJOR, "SCENE_TIMING_MISMATCH", f"{sid}: manifest zamanı senaryodan farklı"))
            if s.get("narration", "").strip() and not m.get("elements"):
                F.append(finding(MAJOR, "SCENE_NO_VISUAL", f"{sid}: anlatım var, görsel öğe yok"))
    total = wins[-1][2] if wins else 0.0
    actual = dp(video)
    if actual is None:
        F.append(finding(MAJOR, "NO_DURATION", "video süresi okunamadı"))
    elif abs(actual - total) > 0.6:
        F.append(finding(MAJOR, "DURATION_MISMATCH", f"video {actual:.2f}s, senaryo {total:.2f}s"))
    samples, mids = {}, []
    for sid, a, b in wins:
        row = []
        for frac in (0.25, 0.75):
            buf = fp(video, a + (b - a) * frac)
            if buf is None:
                F.append(finding(MAJOR, "FRAME_UNREADABLE", f"{sid}@{frac}: kare çıkarılamadı"))
                continue
            st = frame_stats(buf)
            row.append(st)
            if st["mean"] < 10 and st["std"] < 5:
                F.append(finding(MAJOR, "BLACK_FRAME", f"{sid}@{frac}: siyah kare"))
            elif st["std"] < 2:
                F.append(finding(MAJOR, "BLANK_FRAME", f"{sid}@{frac}: boş/tek renk kare"))
            if frac == 0.25:
                mids.append((sid, buf))
        samples[sid] = row
    for (s1, b1), (s2, b2) in zip(mids, mids[1:]):
        if mean_abs_diff(b1, b2) < 1.0:
            F.append(finding(MINOR, "SCENES_LOOK_IDENTICAL", f"{s1}→{s2}: sahne değişimi görünmüyor"))
    ev = {"scope": "frame_integrity_scene_timing_manifest", "scenes_sampled": len(samples),
          "samples": samples, "duration_actual": actual, "duration_expected": total,
          "limitations": "Anlatım-görüntü anlamsal uyumu piksellerden doğrulanmaz; manifest beyanına dayanır."}
    return make_result(CHECKER, PASSED, ev, F)
