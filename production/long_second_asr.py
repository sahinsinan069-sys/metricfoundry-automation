"""Fresh, chapter-wise ASR from the exact encoded documentary. No script prompting."""
import json,re,subprocess,hashlib,difflib,os
from pathlib import Path
import numpy as np
from faster_whisper import WhisperModel
ROOT=Path("output")
VIDEO=ROOT/"jet-engine-long.mp4"
tech=json.loads((ROOT/"technical_report.json").read_text())
speech=json.loads((ROOT/"asr-report.json").read_text())
EXPECTED=hashlib.sha256(VIDEO.read_bytes()).hexdigest()
assert tech["passed"] is True and speech["status"]=="PASSED"
assert tech["video_sha256"]==speech["video_sha256"]==EXPECTED
if os.environ.get("EXPECTED_LONG_SHA"):assert EXPECTED==os.environ["EXPECTED_LONG_SHA"]
chapters=json.loads((ROOT/"chapter-timing.json").read_text())
assert len(chapters)==12
# A fresh model decode per chapter, without initial prompt or reference text.
model=WhisperModel("medium.en",device="cpu",compute_type="int8",cpu_threads=4)
def tokens(s):return re.findall(r"[a-z0-9]+",s.lower())
def edit_distance(a,b):
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        nxt=[i]
        for j,y in enumerate(b,1):nxt.append(min(row[j]+1,nxt[-1]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]
results=[]
for ch in chapters:
    if ch["id"] not in {"chapter-1","chapter-2","chapter-3","chapter-4","chapter-5","chapter-7","chapter-9","chapter-12"}:continue
    start,end=float(ch["start"]),float(ch["end"])
    assert end>start
    pcm=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-xerror","-ss",str(start),"-i",str(VIDEO),"-t",str(end-start),"-map","0:a:0","-ac","1","-ar","16000","-f","f32le","-"])
    audio=np.frombuffer(pcm,dtype="<f4").copy()
    assert len(audio)>0 and np.isfinite(audio).all()
    seg,_=model.transcribe(audio,language="en",beam_size=8,condition_on_previous_text=False,word_timestamps=True,vad_filter=False)
    actual=" ".join(s.text for s in seg)
    ref,hyp=tokens(ch["narration"]),tokens(actual)
    edits=[]
    for tag,i,j,k,l in difflib.SequenceMatcher(None,ref,hyp,autojunk=False).get_opcodes():
        if tag!="equal":edits.append({"type":tag,"expected":" ".join(ref[i:j]),"actual":" ".join(hyp[k:l]),"reference_word_count":j-i})
    wer=edit_distance(ref,hyp)/max(1,len(ref))
    max_missing=max((e["reference_word_count"] for e in edits if e["type"]=="delete"),default=0)
    row={"chapter":ch["id"],"title":ch["title"],"start":start,"end":end,"word_error_rate":wer,"reference_words":len(ref),"transcribed_words":len(hyp),"largest_deleted_run":max_missing,"edits":edits,"transcript":actual,"status":"PASS" if wer<=.05 and max_missing<4 else "REVIEW"}
    results.append(row);print(ch["id"],row["status"],"WER",round(wer,4),"longest missing",max_missing,flush=True)
report={"video_sha256":EXPECTED,"method":"fresh independent decoding per chapter from encoded MP4, medium.en beam 8, no reference prompt; second model, targeted eight chapters","chapters":results,"status":"EDITORIAL_REVIEW_REQUIRED","audited_chapters_threshold_pass":all(x["status"]=="PASS" for x in results),"limitations":"ASR alone cannot prove intelligibility or scientific truth. Review exact technical terminology and deletions."}
Path("second-model-evidence").mkdir(exist_ok=True)
Path("second-model-evidence/chapter-asr.json").write_text(json.dumps(report,indent=2))
