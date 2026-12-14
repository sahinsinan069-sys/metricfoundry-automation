"""Normalize and independently verify the actual encoded AAC stream.
The original video never leaves the user's local working area.
No YouTube or TikTok credentials or APIs are used."""
import hashlib,json,re,subprocess
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel
src=Path("audio-evidence");out=Path("encoded-audio-evidence");out.mkdir(exist_ok=True)
plan=json.loads(Path("tiktok_v4/repair_plan.json").read_text())
model=WhisperModel("small.en",device="cpu",compute_type="int8",cpu_threads=2)
def run(args):return subprocess.run(args,check=True,capture_output=True,text=True)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def measure(p):
    log=run(["ffmpeg","-hide_banner","-nostats","-i",str(p),"-map","0:a:0","-af","loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json","-f","null","-"]).stderr
    return json.loads(log[log.rfind("{"):log.rfind("}")+1])
def streamhash(p):return run(["ffmpeg","-v","error","-i",str(p),"-map","0:a:0","-c","copy","-f","hash","-hash","sha256","-"]).stdout.strip()
def tokens(s):return re.findall(r"[a-z0-9]+",s.lower())
def wer(a,b):
    a,b=tokens(a),tokens(b);row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):nxt.append(min(nxt[-1]+1,row[j]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]/max(1,len(a))
def stamp(t):
    ms=round(t*1000);return f"{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}"
for item in plan["items"]:
    ident=item["id"];wav=src/(ident+"-piper.wav");prior=json.loads((src/(ident+"-piper.json")).read_text())
    assert sha(wav)==prior["audio_sha256"] and item["source_sha256"]==prior["source_video_sha256"]
    m=measure(wav)
    filt="loudnorm=I=-16:TP=-1.5:LRA=11:linear=true:measured_I={input_i}:measured_TP={input_tp}:measured_LRA={input_lra}:measured_thresh={input_thresh}:offset={target_offset}".format(**m)
    audio=out/(ident+"-v3-final.m4a")
    run(["ffmpeg","-v","error","-y","-i",str(wav),"-af",filt,"-ar","48000","-c:a","aac","-b:a","160k",str(audio)])
    l=measure(audio)
    rows=[];cues=[];start=0
    for i,(expected,end) in enumerate(zip(item["narration"],item["scene_ends"])):
        raw=subprocess.check_output(["ffmpeg","-v","error","-xerror","-ss",str(start),"-i",str(audio),"-t",str(end-start),"-ac","1","-ar","16000","-f","f32le","-"])
        y=np.frombuffer(raw,dtype="<f4").copy()
        seg,_=model.transcribe(y,language="en",beam_size=5,word_timestamps=True,condition_on_previous_text=False)
        segments=list(seg);actual=" ".join(s.text for s in segments)
        words=[{"start":start+float(w.start),"end":start+float(w.end),"word":w.word.strip()} for s in segments for w in (s.words or [])]
        rows.append({"scene":i+1,"start":start,"end":end,"expected":expected,"actual":actual,"wer":wer(expected,actual),"word_timestamps":words})
        start=end
    report={"source_video_sha256":item["source_sha256"],"source_wav_sha256":sha(wav),"encoded_audio_sha256":sha(audio),"encoded_audio_stream_hash":streamhash(audio),"provenance":prior["provenance"],"lufs":float(l["input_i"]),"true_peak_dbtp":float(l["input_tp"]),"scenes":rows,"status":"human_review_required","publish_allowed":False}
    (out/(ident+"-v3-final.json")).write_text(json.dumps(report,indent=2))
    print(ident,report["lufs"],report["true_peak_dbtp"],[(r["scene"],r["wer"],r["actual"]) for r in rows],flush=True)
