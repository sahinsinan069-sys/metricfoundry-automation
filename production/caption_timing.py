"""Readable subtitle scheduling, with bounded pitch-preserving narration slowdown.
This allocates time by character count; it does not claim word-level ASR alignment.
"""
import math
def groups(text, max_words=5, max_chars=42):
    result=[];row=[]
    for word in text.split():
        if row and (len(row)>=max_words or len(" ".join(row+[word]))>max_chars):
            result.append(" ".join(row));row=[]
        row.append(word)
    if row:result.append(" ".join(row))
    return result
def minimum_seconds(captions, cps=18.5, minimum=.36):
    return sum(max(minimum,len(c)/cps) for c in captions)
def allocate(captions,start,duration,cps=18.5,minimum=.36):
    if not captions or not math.isfinite(duration) or duration<=0:raise ValueError("invalid caption interval")
    mins=[max(minimum,len(c)/cps) for c in captions]
    needed=sum(mins)
    if duration+1e-6<needed:raise ValueError("Speech too fast for readable subtitles")
    extra=duration-needed;pos=start;out=[]
    for c,m in zip(captions,mins):
        end=pos+m+extra*m/needed
        out.append((pos,end,c));pos=end
    a,_,c=out[-1];out[-1]=(a,start+duration,c)
    return out
def fit_audio(audio,rate,captions):
    # Imported lazily so pure planning tests do not need audio dependencies.
    import numpy as np, subprocess
    target=minimum_seconds(captions)+.04
    measured=len(audio)/rate
    if measured>=target:return audio
    factor=measured/(target+.04)
    if factor<.78:raise ValueError("Narration must be rewritten, required slowdown exceeds limit")
    raw=subprocess.check_output(["ffmpeg","-nostdin","-v","error","-f","f32le","-ar",str(rate),"-ac","1","-i","-","-af",f"atempo={factor:.8f}","-f","f32le","-"],input=np.asarray(audio,dtype="<f4").tobytes())
    result=np.frombuffer(raw,dtype="<f4").copy()
    if len(result)/rate<minimum_seconds(captions):raise ValueError("Audio slowdown did not achieve readable timing")
    return result
