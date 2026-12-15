"""Uçtan uca: gerçek render edilmiş paket -> orkestratör -> imzalı kayıt -> kapı.
NOT: transcript fixture'ı gerçek Whisper çıktısı değildir (Whisper bu ortamda kurulu değil)."""
import os, random, shutil, subprocess, tempfile, unittest
from helpers import *
import quality_orchestrator as qo
import check_enforce_readiness as cer


def fixture_policy(d):
    p = os.path.join(d, "test_policy.json")
    jdump(dict(jload(os.path.join(ROOT, "config", "platform_policy.json")), last_verified="test-fixture"), p)
    return p


def run(d, key=KEY, mode="enforce", **kw):
    out = tempfile.mkdtemp(); rec, dec = qo.run(d, key, mode, out_dir=out, policy_path=fixture_policy(d), **kw); return rec, dec, out


def codes(dec):
    return {f["code"] for f in dec["findings"]}


def regate(d, rec, mode="enforce", key=KEY):
    return qp.evaluate_gate(rec, mode, d, key)


class E2E(unittest.TestCase):
    def setUp(self):
        os.environ["QUALITY_RECORD_KEY"] = KEY

    def test_all_pass_allows_and_cli_agrees(self):
        d = fresh_package(); rec, dec, out = run(d)
        self.assertEqual(dec["decision"], "ALLOW", dec["reasons"])
        self.assertEqual({k: v["status"] for k, v in rec["dimensions"].items()}, {k: "PASSED" for k in qp.DIMENSIONS})
        self.assertEqual(qp.main(["--record", os.path.join(out, "quality_record.json"), "--package", d, "--mode", "enforce"]), 0)
        for n in ("video", "subtitles", "script", "metadata", "scenario", "claims", "assets", "transcript", "render_manifest", "technical_report"):
            self.assertIn(n, rec["bindings"])

    def test_semantic_needs_both_whisper_and_factual(self):
        d = fresh_package(); os.remove(os.path.join(d, "claims.json")); drop_file_from_package(d, "claims")
        rec, dec, _ = run(d); self.assertEqual(rec["dimensions"]["semantic"]["status"], "NOT_RUN"); self.assertEqual(dec["decision"], "BLOCK")
        self.assertEqual(rec["dimensions"]["semantic"]["evidence"]["components"], {"whisper_script_match": "PASSED", "factual_review": "NOT_RUN"})

    def test_missing_transcript_is_not_run_and_blocks(self):
        d = fresh_package(); drop_file_from_package(d, "transcript")
        rec, dec, _ = run(d); self.assertEqual(rec["dimensions"]["semantic"]["status"], "NOT_RUN"); self.assertEqual(dec["decision"], "BLOCK")

    def test_whisper_only_semantic_record_is_rejected_by_gate(self):
        d = fresh_package(); rec, _, _ = run(d)
        qp.set_result(rec, "semantic", qp.PASSED, "whisper_script_match", {"wer": 0.0}); qp.sign_record(rec, KEY)
        self.assertEqual(regate(d, rec)["decision"], "BLOCK")

    def test_signed_inconsistent_artifact_hash_blocks(self):
        d = fresh_package(); rec, _, _ = run(d)
        rec["artifact_sha256"] = "0" * 64
        qp.sign_record(rec, KEY)
        self.assertEqual(regate(d, rec)["decision"], "BLOCK")

    def test_signed_future_review_blocks_with_age_limit(self):
        d = fresh_package(); rec, _, _ = run(d)
        rec["dimensions"]["technical"]["checked_at"] = "2099-01-01T00:00:00+00:00"
        qp.sign_record(rec, KEY)
        dec = qp.evaluate_gate(rec, "enforce", d, KEY, max_age_hours=24)
        self.assertEqual(dec["decision"], "BLOCK")
        self.assertTrue(any("future" in x for x in dec["reasons"]))

    def test_signed_human_review_without_reviewer_blocks(self):
        d = fresh_package(); rec, _, _ = run(d)
        rec["dimensions"]["visual"]["checker"] = "human_review"
        rec["dimensions"]["visual"].pop("reviewer", None)
        rec["dimensions"]["visual"]["evidence"] = {"note": "fixture"}
        qp.sign_record(rec, KEY)
        self.assertEqual(regate(d, rec)["decision"], "BLOCK")

    def test_unsigned_package_addition_blocks(self):
        d = fresh_package(); rec, dec, _ = run(d)
        self.assertEqual(dec["decision"], "ALLOW")
        jdump({"extra": True}, os.path.join(d, "extra.json"))
        p = os.path.join(d, "package.json"); pkg = jload(p)
        pkg["files"]["extra"] = "extra.json"; jdump(pkg, p)
        self.assertEqual(regate(d, rec)["decision"], "BLOCK")

    def test_package_identity_change_blocks(self):
        d = fresh_package(); rec, dec, _ = run(d)
        self.assertEqual(dec["decision"], "ALLOW")
        p = os.path.join(d, "package.json"); pkg = jload(p)
        pkg["video_id"] = "different-video"; jdump(pkg, p)
        self.assertEqual(regate(d, rec)["decision"], "BLOCK")

    def test_video_replaced_after_check_blocks(self):
        d = fresh_package(); rec, dec, _ = run(d); self.assertEqual(dec["decision"], "ALLOW")
        open(os.path.join(d, "video.mp4"), "ab").write(b"x"); r = regate(d, rec)
        self.assertEqual(r["decision"], "BLOCK"); self.assertTrue(any("video" in x for x in r["reasons"]))

    def test_each_bound_file_tamper_blocks(self):
        for name in ("subtitles.srt", "script.txt", "metadata.json", "claims.json", "assets.json", "transcript.json", "scenario.json"):
            d = fresh_package(); rec, _, _ = run(d); open(os.path.join(d, name), "a").write(" ")
            self.assertEqual(regate(d, rec)["decision"], "BLOCK", name)

    def test_snapshot_and_policy_tamper_blocks(self):
        for name in ("sources/src1.txt", "platform_policy.snapshot.json"):
            d = fresh_package(); rec, dec, _ = run(d)
            self.assertEqual(dec["decision"], "ALLOW")
            self.assertIn("platform_policy_snapshot", rec["bindings"])
            self.assertIn("source_snapshot:sources/src1.txt", rec["bindings"])
            with open(os.path.join(d, name), "a") as f: f.write(" ")
            self.assertEqual(regate(d, rec)["decision"], "BLOCK", name)

    def test_source_path_escape_refused(self):
        d = fresh_package(); p = os.path.join(d, "claims.json")
        c = jload(p); c["claims"][0]["sources"][0]["snapshot_file"] = "../../outside.txt"; jdump(c, p)
        with self.assertRaises(ValueError): run(d)

    def test_failed_review_cannot_be_overridden(self):
        d = fresh_package(); c = jload(os.path.join(d, "claims.json"))
        c["claims"][0]["sources"][0]["excerpt"] = "unsupported statement"
        jdump(c, os.path.join(d, "claims.json"))
        rec, dec, out = run(d)
        self.assertEqual(rec["dimensions"]["semantic"]["status"], "FAILED")
        with self.assertRaises(ValueError):
            qo.add_review(os.path.join(out,"quality_record.json"), d, "semantic", "fixture", "override", KEY)

    def test_audio_fix_requires_reaudit(self):
        d = fresh_package(); v = os.path.join(d, "video.mp4"); fixed = os.path.join(d, "fixed.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", v, "-af", "volume=1.2", "-c:v", "copy", fixed], check=True); os.replace(fixed, v)
        mf = jload(os.path.join(d, "render_manifest.json")); mf["video_sha256"] = sha(d, "video.mp4"); jdump(mf, os.path.join(d, "render_manifest.json"))
        rec, dec, _ = run(d)  # eski technical_report yeni videoya ait değil
        self.assertEqual(rec["dimensions"]["technical"]["status"], "FAILED"); self.assertIn("TECHNICAL_REPORT_STALE", codes(dec)); self.assertEqual(dec["decision"], "BLOCK")
        tr = jload(os.path.join(d, "technical_report.json")); tr["video_sha256"] = sha(d, "video.mp4"); jdump(tr, os.path.join(d, "technical_report.json"))
        self.assertEqual(run(d)[1]["decision"], "ALLOW")

    def test_forged_record_without_key_is_blocked(self):
        d = fresh_package(); rec, _, _ = run(d)
        rec["dimensions"]["semantic"]["status"] = "PASSED"; rec["video_id"] = "forged"
        self.assertEqual(regate(d, rec)["decision"], "BLOCK")
        rec2 = qp.sign_record(dict(rec), "attacker-key"); self.assertEqual(regate(d, rec2)["decision"], "BLOCK")

    def test_edited_status_in_saved_json_is_detected(self):
        d = fresh_package(); rec, _, out = run(d); p = os.path.join(out, "quality_record.json")
        rec["dimensions"]["visual"]["checker"] = "human_review"; qp.save_json(rec, p)
        self.assertEqual(qp.main(["--record", p, "--package", d, "--mode", "enforce"]), 1)

    def test_shadow_mode_records_would_block_but_does_not_change_behaviour(self):
        d = fresh_package(); drop_file_from_package(d, "transcript"); rec, dec, out = run(d, mode="shadow")
        self.assertTrue(dec["would_block"]); self.assertEqual(dec["mode"], "shadow")
        self.assertEqual(qp.main(["--record", os.path.join(out, "quality_record.json"), "--package", d, "--mode", "shadow", "--decision-out", os.path.join(out, "d2.json")]), 0)
        self.assertTrue(jload(os.path.join(out, "d2.json"))["would_block"])
        self.assertEqual(qo.main(["run", "--package", d, "--out", out, "--mode", "shadow"]), 0)
        self.assertEqual(qo.main(["run", "--package", d, "--out", out, "--mode", "enforce"]), 1)

    def test_critical_factual_error_not_hidden(self):
        d = fresh_package(); c = jload(os.path.join(d, "claims.json")); c["claims"][0]["sources"][0]["excerpt"] = "fabricated statement"; jdump(c, os.path.join(d, "claims.json"))
        rec, dec, out = run(d, mode="shadow")
        self.assertIn("EXCERPT_NOT_IN_SNAPSHOT", codes(dec)); self.assertEqual(rec["dimensions"]["semantic"]["status"], "FAILED")
        self.assertTrue(any(f["severity"] == "CRITICAL" for f in dec["findings"]))

    def test_policy_failure_blocks(self):
        d = fresh_package(); a = jload(os.path.join(d, "assets.json")); a["assets"].append({"id": "m", "type": "music", "license": "Unknown", "source_url": "https://x"}); jdump(a, os.path.join(d, "assets.json"))
        rec, dec, _ = run(d); self.assertEqual(rec["dimensions"]["policy"]["status"], "FAILED"); self.assertEqual(dec["decision"], "BLOCK")

    def test_no_manifest_visual_not_run_then_human_review(self):
        d = fresh_package(); drop_file_from_package(d, "render_manifest")
        rec, dec, out = run(d); self.assertEqual(rec["dimensions"]["visual"]["status"], "NOT_RUN"); self.assertEqual(dec["decision"], "BLOCK")
        rp = os.path.join(out, "quality_record.json")
        qo.add_review(rp, d, "visual", "sinan", "kareler elle incelendi", KEY)
        self.assertEqual(regate(d, qp.load_record(rp))["decision"], "ALLOW")

    def test_human_review_refuses_tampered_or_unsigned(self):
        d = fresh_package(); drop_file_from_package(d, "render_manifest"); _, _, out = run(d); rp = os.path.join(out, "quality_record.json")
        open(os.path.join(d, "script.txt"), "a").write("x")
        with self.assertRaises(ValueError): qo.add_review(rp, d, "visual", "sinan", "n", KEY)
        with self.assertRaises(ValueError): qo.add_review(rp, d, "visual", "sinan", "n", "wrong-key")

    def test_unsigned_run_without_key(self):
        d = fresh_package(); rec, dec, _ = run(d, key=None, mode="shadow")
        self.assertTrue(rec.get("unsigned")); self.assertTrue(dec["would_block"]); self.assertTrue(any("anahtar" in r for r in dec["reasons"]))

    def test_checker_crash_is_visible_and_blocks(self):
        d = fresh_package()
        def boom(v, t): raise RuntimeError("ffmpeg patladı")
        rec, dec, _ = run(d, frame_provider=boom); self.assertIn("CHECKER_CRASH", codes(dec)); self.assertEqual(dec["decision"], "BLOCK")

    def test_missing_required_file_raises_and_cli_shadow_survives(self):
        d = fresh_package(); os.remove(os.path.join(d, "subtitles.srt"))
        with self.assertRaises(ValueError): qo.run(d, KEY, "shadow")
        out = tempfile.mkdtemp(); self.assertEqual(qo.main(["run", "--package", d, "--out", out, "--mode", "shadow"]), 0)
        self.assertEqual(jload(os.path.join(out, "quality_decision.json"))["decision"], "ERROR")

    def test_records_stored_with_run_context(self):
        d = fresh_package(); rec, _, out = run(d, run_context={"GITHUB_RUN_ID": "123", "GITHUB_SHA": "abc"})
        self.assertEqual(rec["run_context"]["GITHUB_RUN_ID"], "123"); self.assertTrue(os.path.isfile(os.path.join(out, "quality_record.json")))


class Readiness(unittest.TestCase):
    def collect(self, n, mutate=None):
        root = tempfile.mkdtemp()
        for i in range(n):
            d = fresh_package(f"vid-{i % 3}")
            if mutate: mutate(d, i)
            out = os.path.join(root, f"r{i}"); qo.run(d, KEY, "shadow", out_dir=out, policy_path=fixture_policy(d), run_context={"GITHUB_RUN_ID": str(i+1)})
        return root

    def test_replayable_allow_rejects_missing_signed_source(self):
        d = fresh_package(); rec, dec, _ = run(d, mode="shadow")
        self.assertTrue(cer.replayable_allow(rec, dec, d, KEY))
        pkg = qp.load_package(d)
        source = next(p for n,p in pkg["paths"].items() if n.startswith("source_snapshot:"))
        os.remove(source)
        self.assertFalse(cer.replayable_allow(rec, dec, d, KEY))

    def test_transient_diagnostic_never_counts_as_replayable(self):
        d = fresh_package(); rec, dec, _ = run(d, mode="shadow")
        jdump({"deployment_allowed": False}, os.path.join(d, "retention-boundary.json"))
        self.assertFalse(cer.replayable_allow(rec, dec, d, KEY))

    def test_production_readiness_rejects_record_only_allow(self):
        root = self.collect(4)
        ok, why, info = cer.evaluate(root, KEY, min_runs=4, min_videos=3, require_provenance=True)
        self.assertFalse(ok)
        self.assertEqual(info["replayable_allow"], 0)
        self.assertTrue(any("replayable ALLOW" in x for x in why))

    def test_not_ready_when_few_runs(self):
        ok, why, _ = cer.evaluate(self.collect(2), KEY); self.assertFalse(ok); self.assertTrue(any("yetersiz" in w for w in why))

    def test_ready_after_enough_clean_runs_and_requires_key(self):
        root = self.collect(4)
        ok, why, info = cer.evaluate(root, KEY, min_runs=4, min_videos=3); self.assertTrue(ok, why); self.assertEqual(info["would_block"], 0)
        self.assertFalse(cer.evaluate(root, None, min_runs=4, min_videos=3)[0])
        self.assertFalse(cer.evaluate(root, "wrong", min_runs=4, min_videos=3)[0])

    def test_findings_order_only_is_not_tampering(self):
        root = self.collect(4, lambda d,i: drop_file_from_package(d,"render_manifest"))
        p = os.path.join(root, "r0", "quality_decision.json")
        dec = jload(p)
        dec["findings"] = list(reversed(dec["findings"]))
        qp.sign_decision(dec,KEY);jdump(dec,p)
        ok,why,_=cer.evaluate(root,KEY,min_runs=4,min_videos=3)
        self.assertNotIn("record/decision findings mismatch",why)
        dec["findings"].append({"code":"fake","severity":"MINOR","message":"tamper"})
        qp.sign_decision(dec,KEY);jdump(dec,p)
        self.assertIn("record/decision findings mismatch",cer.evaluate(root,KEY,min_runs=4,min_videos=3)[1])

    def test_production_readiness_rejects_fixture_ids_without_api_provenance(self):
        root = self.collect(4)
        ok, why, _ = cer.evaluate(root, KEY, min_runs=4, min_videos=3, require_provenance=True)
        self.assertFalse(ok)
        self.assertTrue(any("unverified external run provenance" in w for w in why))

    def test_readiness_rejects_tampered_decision(self):
        root = self.collect(4)
        p = os.path.join(root, "r0", "quality_decision.json")
        dec = jload(p)
        dec["video_id"] = "unrelated"
        jdump(dec, p)
        ok, why, _ = cer.evaluate(root, KEY, min_runs=4, min_videos=3)
        self.assertFalse(ok)
        self.assertIn("record/decision video identity mismatch", why)

    def test_readiness_rejects_inconsistent_decision(self):
        root = self.collect(4)
        p = os.path.join(root, "r0", "quality_decision.json")
        dec = jload(p)
        dec["would_block"] = not dec["would_block"]
        jdump(dec, p)
        self.assertFalse(cer.evaluate(root, KEY, min_runs=4, min_videos=3)[0])

    def test_signed_allow_cannot_override_failed_dimension(self):
        root = self.collect(4, lambda d,i: drop_file_from_package(d,"render_manifest") if i==0 else None)
        p = os.path.join(root,"r0","quality_decision.json")
        dec = jload(p); dec["decision"]="ALLOW"; dec["would_block"]=False; qp.sign_decision(dec,KEY); jdump(dec,p)
        ok,why,_ = cer.evaluate(root,KEY,min_runs=4,min_videos=3)
        self.assertFalse(ok)
        self.assertTrue(any("contradicts recomputed" in w for w in why),why)

    def test_not_ready_when_a_dimension_never_passed_or_crashed(self):
        root = self.collect(4, lambda d, i: drop_file_from_package(d, "render_manifest"))
        ok, why, _ = cer.evaluate(root, KEY, min_runs=4, min_videos=3); self.assertFalse(ok); self.assertTrue(any("visual" in w for w in why))


if __name__ == "__main__":
    unittest.main()
