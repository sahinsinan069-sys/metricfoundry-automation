import json, pathlib, os
q=json.loads(pathlib.Path("production/editorial-queue.json").read_text())
seen=set()
items=[]
for item in q["items"]:
    ident=item["id"]
    if ident in seen:
        raise ValueError("Duplicate topic: "+ident)
    seen.add(ident)
    if item.get("youtube_id") or item.get("format")=="long":
        continue
    if not (item["status"]=="planned" or (item["status"]=="render_failed" and item.get("render_attempts",1)<3)):
        continue
    script=item.get("renderer","")
    if not script or pathlib.Path(script).name!=script or not script.startswith("render_") or not script.endswith(".py"):
        continue
    if not (pathlib.Path("production")/script).is_file():
        continue
    items.append({"topic":ident,"script":script})
items=items[:3]
print("Eligible topics:",items)
with open(os.environ["GITHUB_OUTPUT"],"a") as out:
    print("matrix="+json.dumps({"include":items}),file=out)
    print("count="+str(len(items)),file=out)
