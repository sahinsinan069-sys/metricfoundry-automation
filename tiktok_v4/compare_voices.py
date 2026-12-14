"""Offline CPU speech comparison. This creates private review candidates, not publish authorization."""
import os,json,io,wave,hashlib,subprocess,re,importlib.metadata
from pathlib import Path
import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel
root=Path("tiktok_v4"); out=Path("audio-evidence"); out.mkdir(exist_ok=True)
plan=json.loads((root/"repair_plan.json").read_text())
engine=os.environ["ENGINE"]
models=Path("/tmp/mf-models")
if engine=="piper":
    from piper import PiperVoice
    model=PiperVoice.load(str(models/"en_US-ljspeech-high.onnx"))
    def synth(s):
        buf=io.BytesIO()
        with wave.open(buf,"wb") as f:model.synthesize_wav(s,f)
        buf.seek(0);return sf.read(buf,dtype="float32")
    provenance={"package_version":importlib.metadata.version("piper-tts"),"voice":"en_US-ljspeech-high","license_status":"public-domain model card and upstream commercial-use list","model_card_sha256":hashlib.sha256((models/"MODEL_CARD").read_bytes()).hexdigest(),"config_sha256":hashlib.sha256((models/"en_US-ljspeech-high.onnx.json").read_bytes()).hexdigest(),"model_sha256":hashlib.sha256((models/"en_US-ljspeech-high.onnx").read_bytes()).hexdigest()}
else:
    from kokoro_onnx import Kokoro
    model=Kokoro(str(models/"kokoro-v1.0.onnx"),str(models/"voices-v1.0.bin"))
    def synth(s):return model.create(s,voice="af_heart",speed=1.0,lang="en-us")
    provenance={"package_version":importlib.metadata.version("kokoro-onnx"),"voice":"af_heart","license_status":"model Apache-2.0; voice bundle commercial license unresolved, comparison only","model_sha256":hashlib.sha256((models/"kokoro-v1.0.onnx").read_bytes()).hexdigest(),"voices_sha256":hashlib.sha256((models/"voices-v1.0.bin").read_bytes()).hexdigest()}
asr=WhisperModel("small.en",device="cpu",compute_type="int8",cpu_threads=2)
def tokens(s):return re.findall(r"[a-z0-9]+",s.lower())
def resample(x,sr,speed):
    return np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-f","f32le","-ar",str(sr),"-ac","1","-i","-","-af",f"atempo={speed}","-ar","48000","-f","f32le","-"],input=np.asarray(x,dtype="<f4").tobytes()),dtype="<f4").copy()
def wer(a,b):
    a,b=tokens(a),tokens(b);row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):nxt.append(min(nxt[-1]+1,row[j]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]/max(1,len(a))
for item in plan["items"]:
    audio=[];rows=[];start=0
    for i,(s,end) in enumerate(zip(item["narration"],item["scene_ends"])):
        x,sr=synth(s);x=np.asarray(x,dtype=np.float32).reshape(-1)
        assert len(x) and np.isfinite(x).all()
        duration=end-start;raw=len(x)/sr;target=duration-.28
        speed=max(.82,min(1.25,raw/target))
        x=resample(x,sr,speed)
        if len(x)/48000>duration-.10:raise RuntimeError("Narration does not fit scene; rewrite instead of truncation")
        # Keep a small lead-in. No words cut off.
        slot=np.zeros(round(end*48000)-round(start*48000),dtype=np.float32)
        lead=round(.08*48000);slot[lead:lead+len(x)]=x
        audio.append(slot)
        # Independent ASR on the generated scene audio, not the reference text.
        y=np.frombuffer(subprocess.check_output(["ffmpeg","-v","error","-f","f32le","-ar","48000","-ac","1","-i","-","-ar","16000","-f","f32le","-"],input=slot.astype("<f4").tobytes()),dtype="<f4").copy()
        seg,_=asr.transcribe(y,language="en",beam_size=5,condition_on_previous_text=False)
        actual=" ".join(v.text for v in seg)
        rows.append({"scene":i+1,"start":start,"end":end,"raw_duration":raw,"speed":speed,"spoken_duration":len(x)/48000,"expected":s,"actual":actual,"wer":wer(s,actual)})
        start=end
    f=out/(item["id"]+"-"+engine+".wav");sf.write(f,np.concatenate(audio),48000,subtype="PCM_16")
    report={"engine":engine,"provenance":provenance,"source_video_sha256":item["source_sha256"],"audio_sha256":hashlib.sha256(f.read_bytes()).hexdigest(),"scenes":rows,"status":"review_required","human_listening":False,"publish_allowed":False}
    (out/(item["id"]+"-"+engine+".json")).write_text(json.dumps(report,indent=2))
    print(item["id"],engine,[(r["scene"],r["wer"],r["actual"]) for r in rows],flush=True)
