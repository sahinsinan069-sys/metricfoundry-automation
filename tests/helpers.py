import json, os, shutil, subprocess, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "production"))
import quality_policy as qp
import render_generic as rg

KEY = "test-secret-key"
_BASE = None


def jload(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def jdump(o, p):
    json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


def base_package():
    """Bir kez render eder (küçük boyut). NOT: transcript.json GERÇEK Whisper çıktısı değildir;
    senaryo metninden üretilen test fixture'ıdır (Whisper bu sandbox'ta kurulu değil)."""
    global _BASE
    if _BASE and os.path.isdir(_BASE):
        return _BASE
    d = tempfile.mkdtemp(prefix="basepkg_")
    sc = jload(os.path.join(ROOT, "examples", "scenario_short.json"))
    rg.render(sc, d, size=(180, 320))
    script = open(os.path.join(d, "script.txt"), encoding="utf-8").read()
    snap = os.path.join(d, "sources"); os.makedirs(snap)
    text = "Handbook excerpt: Gearboxes trade speed for torque by using gear ratios."
    open(os.path.join(snap, "src1.txt"), "w").write(text)
    jdump({"claims": [{"id": "c1", "text": "Gearboxes trade speed for torque.", "scene_id": "s1", "risk": "normal",
          "sources": [{"id": "src1", "title": "Handbook", "url": "https://example.org/handbook", "retrieved_at": "2026-12-10",
                       "snapshot_file": "sources/src1.txt", "snapshot_sha256": qp.sha256_file(os.path.join(snap, "src1.txt")),
                       "excerpt": "Gearboxes trade speed for torque"}]}]}, os.path.join(d, "claims.json"))
    # Explicitly synthetic fixtures only; never counted as real source evidence.
    claims_path = os.path.join(d, "claims.json")
    doc = jload(claims_path)
    for index, scene in enumerate(sc["scenes"][1:], 2):
        sentence = scene["narration"]
        rel = f"sources/src{index}.txt"
        open(os.path.join(d, rel), "w").write("Synthetic fixture: " + sentence)
        doc["claims"].append({"id": f"c{index}", "text": sentence, "scene_id": scene["id"], "risk": "normal",
          "sources": [{"id": f"src{index}", "title": "Synthetic fixture", "url": "https://example.org/fixture", "retrieved_at": "2026-12-10",
                       "snapshot_file": rel, "snapshot_sha256": qp.sha256_file(os.path.join(d,rel)), "excerpt": sentence}]})
    jdump(doc, claims_path)
    jdump({"assets": [{"id": "a1", "type": "code", "name": "render_generic", "license": "own-created"}]}, os.path.join(d, "assets.json"))
    jdump({"text": script, "segments": []}, os.path.join(d, "transcript.json"))
    vsha = qp.sha256_file(os.path.join(d, "video.mp4"))
    jdump({"passed": True, "video_sha256": vsha, "checks": {"resolution": "ok", "loudness": "ok"}}, os.path.join(d, "technical_report.json"))
    pj = jload(os.path.join(d, "package.json"))
    pj["files"].update({"transcript": "transcript.json", "claims": "claims.json", "assets": "assets.json", "technical_report": "technical_report.json"})
    jdump(pj, os.path.join(d, "package.json"))
    _BASE = d
    return d


def fresh_package(video_id=None):
    d = tempfile.mkdtemp(prefix="pkg_")
    shutil.rmtree(d)
    shutil.copytree(base_package(), d)
    if video_id:
        pj = jload(os.path.join(d, "package.json")); pj["video_id"] = video_id; jdump(pj, os.path.join(d, "package.json"))
    return d


def drop_file_from_package(d, name):
    pj = jload(os.path.join(d, "package.json")); pj["files"].pop(name, None); jdump(pj, os.path.join(d, "package.json"))


def sha(d, name):
    return qp.sha256_file(os.path.join(d, name))
