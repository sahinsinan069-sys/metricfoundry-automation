"""Seslendirme (Whisper çıktısı) – senaryo – altyazı METİN tutarlılığı.

KAPSAM: yalnızca metin uyumu ve altyazı zamanlaması. Bilimsel doğruluk kanıtı DEĞİLDİR;
anlamsal boyut için factual_review ile birlikte değerlendirilir (quality_policy strict mod).
Whisper çalıştırılamazsa (kurulu değil) sonuç NOT_RUN olur; asla PASSED yazılmaz.
"""
import json, re, unicodedata
from quality_policy import make_result, finding, PASSED, FAILED, NOT_RUN, CRITICAL, MAJOR, MINOR

CHECKER = "whisper_script_match"
DEFAULTS = {"max_wer_transcript_vs_script": 0.15, "max_wer_subtitles_vs_script": 0.05,
            "max_cps": 20.0, "min_cue_seconds": 0.3, "duration_slack_seconds": 0.5}


class BackendUnavailable(RuntimeError):
    pass


def normalize_text(s):
    s = unicodedata.normalize("NFKC", s).casefold().replace("i\u0307", "i")
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def tokens(s):
    n = normalize_text(s)
    return n.split(" ") if n else []


def word_error_rate(ref, hyp):
    r, h = tokens(ref), tokens(hyp)
    if not r:
        return 0.0 if not h else 1.0
    prev = list(range(len(h) + 1))
    for i, rw in enumerate(r, 1):
        cur = [i] + [0] * len(h)
        for j, hw in enumerate(h, 1):
            cur[j] = min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (rw != hw))
        prev = cur
    return prev[-1] / len(r)


_T = r"(\d+):(\d{2}):(\d{2})[,.](\d{3})"
_CUE = re.compile(_T + r"\s*-->\s*" + _T)


def _sec(h, m, s, ms):
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def parse_srt(text):
    cues = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = [l for l in block.split("\n") if l.strip()]
        for i, l in enumerate(lines):
            m = _CUE.search(l)
            if m:
                g = m.groups()
                cues.append({"start": _sec(*g[:4]), "end": _sec(*g[4:]), "text": " ".join(lines[i + 1:])})
                break
    return cues


def load_transcript(path):
    """Whisper JSON ({'text','segments'}) veya düz metin. -> (metin, segmentler)."""
    raw = open(path, encoding="utf-8").read()
    try:
        d = json.loads(raw)
        if isinstance(d, dict):
            text = d.get("text") or " ".join(s.get("text", "") for s in d.get("segments", []))
            return text, d.get("segments", [])
    except ValueError:
        pass
    return raw, []


def transcribe(video_path, model="base", language=None):
    """Whisper'ı tembel yükler. Kurulu değilse BackendUnavailable (-> NOT_RUN)."""
    try:
        import whisper
    except ImportError as e:
        raise BackendUnavailable("whisper paketi kurulu değil") from e
    res = whisper.load_model(model).transcribe(video_path, language=language)
    return {"text": res["text"], "segments": res.get("segments", [])}


def subtitle_findings(cues, duration, th):
    f = []
    if not cues:
        return [finding(CRITICAL, "SUBTITLE_EMPTY", "altyazı boş veya ayrıştırılamadı")]
    prev_end = -1.0
    for i, c in enumerate(cues, 1):
        d = c["end"] - c["start"]
        if d <= 0:
            f.append(finding(CRITICAL, "CUE_BAD_TIME", f"cue {i}: bitiş başlangıçtan önce"))
        elif d < th["min_cue_seconds"]:
            f.append(finding(MINOR, "CUE_TOO_SHORT", f"cue {i}: {d:.2f}s"))
        elif len(c["text"]) / d > th["max_cps"]:
            f.append(finding(MAJOR, "CUE_TOO_FAST", f"cue {i}: {len(c['text']) / d:.1f} karakter/sn"))
        if c["start"] < prev_end - 1e-6:
            f.append(finding(MAJOR, "CUE_OVERLAP", f"cue {i}: önceki cue ile çakışıyor"))
        prev_end = max(prev_end, c["end"])
    if duration is not None and cues[-1]["end"] > duration + th["duration_slack_seconds"]:
        f.append(finding(CRITICAL, "SUBTITLE_PAST_END", "altyazı video süresinden sonra bitiyor"))
    return f


def check(script_text, srt_text, transcript_text=None, duration=None, thresholds=None):
    th = dict(DEFAULTS, **(thresholds or {}))
    findings = []
    if not script_text or not script_text.strip():
        return make_result(CHECKER, NOT_RUN, {"reason": "senaryo metni yok"},
                           [finding(MINOR, "NO_SCRIPT", "senaryo olmadan karşılaştırma yapılamaz")])
    cues = parse_srt(srt_text or "")
    findings += subtitle_findings(cues, duration, th)
    sub_text = " ".join(c["text"] for c in cues)
    wer_sub = word_error_rate(script_text, sub_text)
    if wer_sub > th["max_wer_subtitles_vs_script"]:
        findings.append(finding(MAJOR, "SUBTITLE_SCRIPT_MISMATCH", f"altyazı-senaryo WER={wer_sub:.3f}"))
    ev = {"scope": "text_consistency_only", "wer_subtitles_vs_script": round(wer_sub, 4),
          "cue_count": len(cues), "thresholds": th,
          "limitations": "Bilimsel/teknik doğruluk veya görsel uyum kanıtı değildir."}
    if transcript_text is None:
        return make_result(CHECKER, NOT_RUN, dict(ev, reason="Whisper transkripti yok; ses-senaryo uyumu doğrulanmadı"),
                           findings + [finding(MINOR, "NO_TRANSCRIPT", "transkript olmadan PASSED verilmez")])
    wer_tr = word_error_rate(script_text, transcript_text)
    ev["wer_transcript_vs_script"] = round(wer_tr, 4)
    if wer_tr > th["max_wer_transcript_vs_script"]:
        findings.append(finding(CRITICAL, "VOICE_SCRIPT_MISMATCH", f"ses-senaryo WER={wer_tr:.3f}"))
    return make_result(CHECKER, PASSED, ev, findings)
