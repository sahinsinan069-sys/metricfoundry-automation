"""Local preflight for TikTok repair candidates. No platform write actions exist here."""
import hashlib,json,subprocess,math,re
from pathlib import Path
from tiktok_quality.release_guard import decision as strict_decision
from tiktok_quality.subtitle_guard import audit as subtitle_audit,PIN
def digest(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(args):return subprocess.run(args,check=True,capture_output=True,text=True)
def stream_hash(p,kind):
    return run(["ffmpeg","-v","error","-i",str(p),"-map",f"0:{kind}:0","-c","copy","-f","hash","-hash","sha256","-"]).stdout.strip()
def preflight(video,source,encoded_report,ledger,topic,subtitles=None,plan=None):
    p=Path(video);s=Path(source);e=encoded_report
    report={"video_sha256":digest(p),"source_video_sha256":digest(s),"technical_pass":False,"asr_pass":False,"voice_license_verified":False}
    if e.get("source_video_sha256")!=report["source_video_sha256"]:raise ValueError("Wrong repair source")
    report["source_video_preserved"]=stream_hash(p,"v")==stream_hash(s,"v")
    report["audio_stream_hash"]=stream_hash(p,"a")
    report["asr_stream_bound"]=report["audio_stream_hash"]==e.get("encoded_audio_stream_hash")
    info=json.loads(run(["ffprobe","-v","error","-show_streams","-of","json",str(p)]).stdout)
    v=next(x for x in info["streams"] if x["codec_type"]=="video")
    a=next(x for x in info["streams"] if x["codec_type"]=="audio")
    delta=abs(float(v["duration"])-float(a["duration"]))
    log=run(["ffmpeg","-hide_banner","-xerror","-i",str(p),"-af","loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json,silencedetect=n=-45dB:d=2","-vf","blackdetect=d=0.5:pix_th=0.1","-f","null","-"]).stderr
    m=json.loads(log[log.rfind("{"):log.rfind("}")+1])
    lufs,tp=float(m["input_i"]),float(m["input_tp"])
    report.update(lufs=lufs,true_peak_dbtp=tp,av_delta=delta,decode_pass=True)
    report["technical_pass"]=bool(report["source_video_preserved"] and (v["width"],v["height"])==(1080,1920) and v["codec_name"]=="h264" and a["codec_name"]=="aac" and int(a["sample_rate"])==48000 and math.isfinite(lufs) and math.isfinite(tp) and -18<=lufs<=-14 and tp<=-1 and delta<.25 and "black_start:" not in log and "silence_duration:" not in log)
    scenes=e.get("scenes",[])
    report["asr_pass"]=bool(report["asr_stream_bound"] and len(scenes)==4 and all(isinstance(x.get("wer"),(int,float)) and math.isfinite(x["wer"]) and x["wer"]<=.05 for x in scenes))
    provenance=e.get("provenance",{})
    report["voice_license_verified"]=all(provenance.get(k)==v for k,v in PIN.items())
    sub=subtitle_audit(Path(subtitles).read_text(),plan,e) if subtitles and plan else {"status":"BLOCK","findings":["subtitle or canonical plan missing"]}
    report["subtitle_audit"]=sub
    report["asr_pass"]=bool(report["asr_pass"] and sub["status"]=="PASS")
    report["technical_pass"]=bool(report["technical_pass"] and sub["status"]=="PASS")
    item={"candidate_sha256":report["video_sha256"],"topic":topic}
    prior=next((x for x in ledger["history"] if x["topic"]==topic),None)
    if prior:item["original_post_id"]=prior["platform_post_id"]
    report['evidence_sha256']=hashlib.sha256(json.dumps({"encoded_report":e,"subtitle_audit":sub},sort_keys=True,separators=(',',':')).encode()).hexdigest()
    decision=strict_decision(item,report,ledger,review=None,approval=None)
    return {"report":report,"decision":decision,"limitations":"No signed human review or publication authority. Repair-only, preserve existing deliveries."}
def main():
    import argparse
    a=argparse.ArgumentParser()
    for name in ("video","source","encoded-report","ledger","topic","out","subtitles","plan"):a.add_argument("--"+name,required=True)
    args=a.parse_args()
    result=preflight(args.video,args.source,json.loads(Path(args.encoded_report).read_text()),json.loads(Path(args.ledger).read_text()),args.topic,args.subtitles,next(x for x in json.loads(Path(args.plan).read_text())["items"] if x["id"]==args.topic))
    Path(args.out).write_text(json.dumps(result,indent=2))
    print(json.dumps(result,indent=2))
if __name__=="__main__":main()
