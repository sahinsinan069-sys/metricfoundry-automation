"""V8.9 original narration rehearsal, exact encoded ASR; no release authorization."""
import hashlib,json,re,subprocess,wave,os
from pathlib import Path
import numpy as np
from piper import PiperVoice,SynthesisConfig
from faster_whisper import WhisperModel
p=Path('realism_qc/v89-audio-draft');p.mkdir(exist_ok=True)
plan=json.loads(Path('realism_qc/v89-engine-narration.json').read_text())
sha=lambda f:hashlib.sha256(Path(f).read_bytes()).hexdigest()
source='\n'.join(plan['chapters'])
assert hashlib.sha256(source.encode()).hexdigest()==plan['source_text_sha256']
assert len(plan['chapters'])==11
voice=PiperVoice.load('voice/en_US-ljspeech-high.onnx')
rate=22050;cfg=SynthesisConfig(noise_scale=0.,noise_w_scale=0.,length_scale=1.12)
parts=[np.zeros(round(.3*rate),dtype='<i2')];cursor=len(parts[0]);rows=[]
for i,text in enumerate(plan['chapters']):
    f=Path('work')/f'chapter-{i+1:02}.wav'
    with wave.open(str(f),'wb') as w:voice.synthesize_wav(text,w,syn_config=cfg)
    with wave.open(str(f)) as w:
        assert (w.getframerate(),w.getnchannels(),w.getsampwidth())==(rate,1,2)
        x=np.frombuffer(w.readframes(w.getnframes()),dtype='<i2').copy()
    rows.append(dict(chapter=i+1,start_sample=cursor,end_sample=cursor+len(x),start_seconds=cursor/rate,end_seconds=(cursor+len(x))/rate,source_text=text,pcm_sha256=hashlib.sha256(x.tobytes()).hexdigest()))
    parts.append(x);cursor+=len(x);gap=np.zeros(round(.65*rate),dtype='<i2');parts.append(gap);cursor+=len(gap)
    print('CHAPTER SYNTHESIZED',i+1,len(x)/rate,flush=True)
parts.append(np.zeros(round(.5*rate),dtype='<i2'));audio=np.concatenate(parts)
with wave.open('work/raw.wav','wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(audio.tobytes())
for c in rows:assert hashlib.sha256(audio[c['start_sample']:c['end_sample']].tobytes()).hexdigest()==c['pcm_sha256']
out=p/'narration.m4a'
subprocess.run(['ffmpeg','-v','error','-y','-i','work/raw.wav','-af','loudnorm=I=-16:TP=-2:LRA=7','-ar','48000','-ac','1','-c:a','aac','-b:a','96k','-movflags','+faststart',str(out)],check=True)
assert 0<out.stat().st_size<10*1024*1024
log=subprocess.run(['ffmpeg','-hide_banner','-i',str(out),'-af','loudnorm=I=-16:TP=-2:LRA=7:print_format=json','-f','null','-'],capture_output=True,text=True,check=True).stderr
meter=json.loads(re.findall(r'\{[^{}]+\}',log)[-1])
raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(out),'-f','f32le','-ac','1','-ar','16000','-'])
samples=np.frombuffer(raw,dtype='<f4').copy()
assert abs(len(samples)/16000-len(audio)/rate)<.15
asr=WhisperModel('base.en',device='cpu',compute_type='int8',cpu_threads=4)
def tok(s):return re.findall(r"[a-z0-9]+",s.lower())
def audit(expected,heard):
    a,b=tok(expected),tok(heard);dp=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):nxt.append(min(dp[j]+1,nxt[j-1]+1,dp[j-1]+(x!=y)))
        dp=nxt
    return dict(errors=dp[-1],reference_words=len(a),wer=dp[-1]/len(a),heard=heard)
checks=[]
for c in rows:
    a=round(c['start_seconds']*16000);b=round(c['end_seconds']*16000)
    seg,_=asr.transcribe(samples[a:b],beam_size=5,language='en',vad_filter=True,condition_on_previous_text=False)
    heard=' '.join(s.text.strip() for s in seg)
    result=audit(c['source_text'],heard);checks.append(dict(chapter=c['chapter'],**result))
    print('ENCODED CHAPTER ASR',c['chapter'],result['wer'],flush=True)
full=audit(source,' '.join(c['heard'] for c in checks))
report=dict(source_text_sha256=plan['source_text_sha256'],voice_model_sha256=sha('voice/en_US-ljspeech-high.onnx'),raw_pcm_sha256=hashlib.sha256(audio.tobytes()).hexdigest(),aac_sha256=sha(out),aac_bytes=out.stat().st_size,duration_seconds=len(samples)/16000,chapter_count=len(rows),measured_timeline=rows,chapter_asr=checks,concatenated_chapter_asr=full,lufs=float(meter['input_i']),true_peak=float(meter['input_tp']),release='BLOCK',human_listening=False,scope='Actual original en-US synthetic narration draft; independent ASR of exact encoded AAC chapter ranges; no full continuous ASR, no word-level caption timings, no final video, no approved publication. Raw source PCM hash retained, raw bytes not retained.',run_id=os.environ.get('GITHUB_RUN_ID'))
(p/'evidence.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({k:v for k,v in report.items() if k not in ('measured_timeline','chapter_asr','concatenated_chapter_asr')},indent=2),flush=True)
print('ASR AGGREGATE',full['wer'],full['errors'],full['reference_words'],flush=True)
# Retain the exact draft regardless of ASR findings, never convert it into release approval.
