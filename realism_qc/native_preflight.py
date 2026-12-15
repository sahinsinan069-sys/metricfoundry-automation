"""Read-only native production preflight. Never authorizes publishing or spending."""
import hashlib,json,math,re,sys
from pathlib import Path

def inspect(plan,budget,model=None,audio=None):
    issues=[]
    def need(ok,why):
        if not ok: issues.append(why)
    n=plan.get('frame_count');fps=plan.get('fps')
    need(n==816 and fps==24 and plan.get('duration_seconds')==34,'unexpected duration/frame count')
    shots=plan.get('shots',[]);chunks=plan.get('chunks',[])
    need([f for s in shots for f in range(s['start_frame'],s['end_frame']+1)]==list(range(1,817)),'shot coverage')
    need({s['camera_id'] for s in shots}=={'overview','crank_detail','piston_detail'},'camera coverage')
    need(all(s['end_frame']-s['start_frame']+1>=132 for s in shots),'short camera shot')
    need(len(chunks)==23 and [x['index'] for x in chunks]==list(range(23)),'chunk indexing')
    need([f for c in chunks for f in range(c['start'],c['end']+1)]==list(range(1,817)) and all(1<=c['end']-c['start']+1<=36 for c in chunks),'chunk coverage')
    cues=plan.get('cues',[])
    need(len(cues)==6 and [c['cue'] for c in cues]==list(range(1,7)),'cue coverage')
    need(all(0<=c['start']<c['end']<=c['scene_end']-.65+1e-6 and re.fullmatch('[0-9a-f]{64}',c['sha256']) for c in cues),'cue timing or digest')
    need(all(a['scene_end']<=b['start'] for a,b in zip(cues,cues[1:])) and bool(cues) and cues[-1]['scene_end']==34 and 34-cues[-1]['end']>=1.75,'cue overlap or ending')
    tests=plan.get('per_cue_results',[])
    need(len(tests)==24 and {(t['cue'],t['file'],t['vad']) for t in tests}=={(i,f,v) for i in range(1,7) for f in ('narration.wav','mix.wav') for v in (False,True)} and all(t['wer']==0 for t in tests),'24 unique zero-WER observations')
    results=plan.get('audio_results',{})
    need(set(results)=={'narration.wav','mix.wav'} and all(r['status']=='PASS' and r['wer']==0 and all(r['terms'].values()) and r['true_peak']<=-1 for r in results.values()),'audio result')
    cap=plan.get('maximum_candidate_artifact_bytes')
    need(cap==len(chunks)*plan.get('proposed_segment_cap_bytes',0)+plan.get('proposed_final_cap_bytes',0)==198000000,'artifact upper bound')
    need(budget.get('monthly_budget_minor')==0 and budget.get('allow_paid') is False and budget.get('allow_unknown_cost') is False and budget.get('allow_auto_upgrade') is False,'zero-cost policy')
    need(plan.get('render_authorized') is False and plan.get('release')=='BLOCK','unexpected authorization')
    def hash_matches(path,expected):
        return path is not None and Path(path).is_file() and hashlib.sha256(Path(path).read_bytes()).hexdigest()==expected
    model_ok=hash_matches(model,plan['geometry']['sha256'])
    audio_ok=hash_matches(audio,results.get('mix.wav',{}).get('sha256'))
    blockers=list(issues)
    if not model_ok:blockers.append('exact model bytes missing/mismatched')
    if not audio_ok:blockers.append('exact V6.3 mix bytes missing/mismatched')
    # An inventory is not an account billing attestation. This diagnostic cannot grant one.
    blockers.append('account storage and zero-cost execution not verified')
    blockers.append('new camera timing and full motion not qualified')
    return dict(plan_diagnostic='BLOCK' if issues else 'PASS',model_bytes_verified=model_ok,audio_bytes_verified=audio_ok,issues=issues,blockers=blockers,render='BLOCK',release='BLOCK',scope='read-only preflight, not production or publishing permission')

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('--plan',default='realism_qc/v63-native-story-evidence.json')
    p.add_argument('--budget',default='production/studio-budget.json')
    p.add_argument('--model');p.add_argument('--audio')
    a=p.parse_args()
    r=inspect(json.loads(Path(a.plan).read_text()),json.loads(Path(a.budget).read_text()),a.model,a.audio)
    print(json.dumps(r,indent=2))
    sys.exit(0 if r['plan_diagnostic']=='PASS' else 1)
