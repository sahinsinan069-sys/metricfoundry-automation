"""Independent transcript from encoded MP4; never creates editorial approval."""
import hashlib,json,re,subprocess
import numpy as np
from pathlib import Path
from faster_whisper import WhisperModel
def tokens(s): return re.findall(r"[a-z0-9]+",s.lower())
def distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1): nxt.append(min(row[j]+1,nxt[-1]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]
out=Path("output");files=list(out.glob("*.mp4"))
if len(files)!=1: raise RuntimeError("Expected one rendered MP4")
v=files[0]
report={"video_sha256":hashlib.sha256(v.read_bytes()).hexdigest(),"model":"faster-whisper small.en CPU int8","status":"NOT_RUN"}
try:
    m=WhisperModel("small.en",device="cpu",compute_type="int8",cpu_threads=2)
    pcm=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-xerror","-i",str(v),"-map","0:a:0","-ac","1","-ar","16000","-f","f32le","-"])
    audio=np.frombuffer(pcm,dtype="<f4").copy()
    if not len(audio) or not np.isfinite(audio).all(): raise ValueError("invalid decoded PCM")
    seg,info=m.transcribe(audio,language="en",beam_size=5,word_timestamps=True,condition_on_previous_text=False)
    segments=[{"start":s.start,"end":s.end,"text":s.text,"words":[{"start":w.start,"end":w.end,"word":w.word} for w in (s.words or [])]} for s in seg]
    actual=" ".join(s["text"] for s in segments);expected=(out/"script.txt").read_text()
    a,b=tokens(expected),tokens(actual);wer=distance(a,b)/max(1,len(a))
    report.update(status="PASSED" if a and b and wer<=.15 else "FAILED",word_error_rate=wer,reference_words=len(a),transcribed_words=len(b),text=actual,segments=segments)
except Exception as exc:
    report.update(status="NOT_RUN",error=repr(exc))
(out/"asr-report.json").write_text(json.dumps(report,indent=2)+"\n")
print("ASR",report["status"],report.get("word_error_rate"),report.get("error",""))
