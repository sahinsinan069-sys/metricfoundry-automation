import os, shutil, sys, tempfile, unittest
from datetime import timedelta
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "production"))
import quality_policy as qp

EV = {"note": "x"}
def full(video=None):
    r = qp.new_record("v1", qp.sha256_file(video) if video else None)
    qp.set_result(r, "technical", qp.PASSED, "quality_check", EV)
    qp.set_result(r, "visual", qp.PASSED, "visual_sampling", EV)
    qp.set_result(r, "semantic", qp.PASSED, "whisper_script_match", EV)
    qp.set_result(r, "policy", qp.PASSED, "policy_check", EV)
    return r

class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.v = os.path.join(self.d, "v.mp4")
        open(self.v, "wb").write(b"video")

    def test_all_pass(self):
        self.assertTrue(qp.can_publish(full(self.v), self.v)[0])

    def test_only_technical_blocks(self):  # asıl çelişki
        r = qp.new_record("v1", qp.sha256_file(self.v))
        qp.set_result(r, "technical", qp.PASSED, "quality_check", EV)
        ok, why = qp.can_publish(r, self.v)
        self.assertFalse(ok); self.assertEqual(len(why), 3)

    def test_technical_checker_cannot_pass_semantic(self):
        r = qp.new_record("v1")
        with self.assertRaises(ValueError):
            qp.set_result(r, "semantic", qp.PASSED, "quality_check", EV)

    def test_pass_requires_evidence(self):
        with self.assertRaises(ValueError):
            qp.set_result(qp.new_record("v1"), "technical", qp.PASSED, "quality_check", {})

    def test_human_review_needs_reviewer(self):
        with self.assertRaises(ValueError):
            qp.set_result(qp.new_record("v1"), "visual", qp.PASSED, "human_review", EV)
        r = qp.set_result(qp.new_record("v1"), "visual", qp.PASSED, "human_review", EV, reviewer="sinan")
        self.assertEqual(r["dimensions"]["visual"]["status"], qp.PASSED)

    def test_failed_dimension_blocks(self):
        r = full(self.v)
        qp.set_result(r, "policy", qp.FAILED, "policy_check", {"why": "lisans"})
        self.assertFalse(qp.can_publish(r, self.v)[0])

    def test_missing_or_bad_record_blocks(self):
        self.assertFalse(qp.can_publish(None)[0])
        self.assertFalse(qp.can_publish({"schema_version": 99})[0])

    def test_tampered_forged_status_blocks(self):  # elle JSON'a PASSED yazma
        r = qp.new_record("v1")
        for d in qp.DIMENSIONS:
            r["dimensions"][d] = {"status": qp.PASSED}
        self.assertFalse(qp.can_publish(r)[0])

    def test_file_changed_after_check_blocks(self):
        r = full(self.v)
        open(self.v, "wb").write(b"other")
        ok, why = qp.can_publish(r, self.v)
        self.assertFalse(ok); self.assertIn("değişmiş", why[0])

    def test_missing_file_blocks(self):
        r = full(self.v); os.unlink(self.v)
        self.assertFalse(qp.can_publish(r, self.v)[0])

    def test_stale_blocks(self):
        r = full(self.v)
        later = qp._now() + timedelta(hours=100)
        self.assertFalse(qp.can_publish(r, self.v, max_age_hours=24, now=later)[0])

    def test_legacy_migration_never_passes(self):
        r = qp.migrate_legacy({"quality_passed": True}, "v1")
        self.assertFalse(qp.can_publish(r)[0])
        self.assertTrue(r["legacy_technical_flag"])

    def test_atomic_save_roundtrip_and_corrupt_load(self):
        p = os.path.join(self.d, "q.json")
        r = full(self.v); qp.save_record(r, p)
        self.assertEqual(qp.load_record(p), r)
        open(p, "w").write("{bozuk")
        self.assertIsNone(qp.load_record(p))

    def test_cli_exit_codes(self):
        p = os.path.join(self.d, "q.json")
        qp.save_record(full(self.v), p)
        self.assertEqual(qp.main(["--record", p, "--video", self.v]), 1)  # legacy unsigned CLI must fail closed
        self.assertEqual(qp.main(["--record", p + ".yok"]), 1)



# ---------------- v2: ek güvenlik testleri ----------------
import json
KEY = "k-secret"


def signed(video):
    r = qp.new_record("v1", qp.sha256_file(video), {"video": qp.sha256_file(video), "subtitles": "a" * 64, "script": "b" * 64, "metadata": "c" * 64})
    qp.set_result(r, "technical", qp.PASSED, "quality_check", EV)
    qp.set_result(r, "visual", qp.PASSED, "visual_sampling", EV)
    qp.set_result(r, "semantic", qp.PASSED, "semantic_composite", {"components": {"whisper_script_match": "PASSED", "factual_review": "PASSED"}})
    qp.set_result(r, "policy", qp.PASSED, "policy_check", EV)
    return qp.sign_record(r, KEY)


class Security(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); self.v = os.path.join(self.d, "v.mp4"); open(self.v, "wb").write(b"video")

    def test_signature_roundtrip_and_tamper(self):
        r = signed(self.v)
        self.assertTrue(qp.verify_signature(r, KEY)[0])
        r["video_id"] = "other"
        self.assertFalse(qp.verify_signature(r, KEY)[0])

    def test_wrong_or_missing_key(self):
        r = signed(self.v)
        self.assertFalse(qp.verify_signature(r, "other")[0]); self.assertFalse(qp.verify_signature(r, None)[0])
        self.assertFalse(qp.can_publish(r, key=None, require_signature=True)[0])

    def test_unsigned_forged_record_blocked_when_signature_required(self):
        r = qp.new_record("v1", qp.sha256_file(self.v))
        for d in qp.DIMENSIONS:
            qp.set_result(r, d, qp.PASSED, sorted(qp.ALLOWED_CHECKERS[d] - {"human_review"})[0], EV)
        self.assertTrue(qp.can_publish(r)[0])  # eski mod: kabul (geriye uyum)
        ok, why = qp.can_publish(r, key=KEY, require_signature=True); self.assertFalse(ok); self.assertIn("imzasız", why[0])

    def test_status_flip_after_signing_detected(self):
        r = signed(self.v); r["dimensions"]["visual"]["evidence"] = {"note": "forged"}
        self.assertFalse(qp.can_publish(r, key=KEY, require_signature=True)[0])

    def test_strict_requires_semantic_components(self):
        r = qp.new_record("v1", qp.sha256_file(self.v), {"video": qp.sha256_file(self.v), "subtitles": "a" * 64, "script": "b" * 64, "metadata": "c" * 64})
        for d, c in (("technical", "quality_check"), ("visual", "visual_sampling"), ("semantic", "whisper_script_match"), ("policy", "policy_check")):
            qp.set_result(r, d, qp.PASSED, c, EV)
        qp.sign_record(r, KEY)
        ok, why = qp.can_publish(r, key=KEY, require_signature=True, strict=True)
        self.assertFalse(ok); self.assertTrue(any("Whisper" in x for x in why))

    def test_strict_requires_all_bindings(self):
        r = signed(self.v); del r["bindings"]["subtitles"]; qp.sign_record(r, KEY)
        self.assertFalse(qp.can_publish(r, key=KEY, require_signature=True, strict=True)[0])

    def test_bindings_files_mismatch_and_unverified_binding(self):
        r = signed(self.v)
        ok, why = qp.can_publish(r, files={"video": self.v}, key=KEY, require_signature=True)
        self.assertFalse(ok); self.assertTrue(any("doğrulanacak dosya verilmedi" in x for x in why))

    def test_human_review_requires_reviewer_and_scope(self):
        r = qp.new_record("v1")
        with self.assertRaises(ValueError): qp.set_result(r, "technical", qp.PASSED, "human_review", EV, reviewer="x")  # teknik için yetki yok

    def test_findings_do_not_count_as_evidence(self):
        with self.assertRaises(ValueError): qp.set_result(qp.new_record("v1"), "technical", qp.PASSED, "quality_check", {"findings": []})

    def test_blocking_finding_forces_failed(self):
        r = qp.make_result("quality_check", qp.PASSED, {"a": 1}, [qp.finding(qp.MAJOR, "X", "m")]); self.assertEqual(r["status"], qp.FAILED)
        r = qp.make_result("quality_check", qp.PASSED, {"a": 1}, [qp.finding(qp.MINOR, "X", "m")]); self.assertEqual(r["status"], qp.PASSED)

    def test_package_path_traversal_rejected(self):
        p = tempfile.mkdtemp(); json.dump({"video_id": "x", "files": {"video": "../../etc/passwd"}}, open(os.path.join(p, "package.json"), "w"))
        with self.assertRaises(ValueError): qp.load_package(p)

    def test_cli_modes(self):
        r = signed(self.v); rp = os.path.join(self.d, "r.json"); qp.save_json(r, rp)
        pk = os.path.join(self.d, "pkg"); os.makedirs(pk)
        for n in ("subtitles", "script", "metadata"):
            open(os.path.join(pk, n), "w").write(n)
        shutil.copy(self.v, os.path.join(pk, "video"))
        json.dump({"video_id": "v1", "files": {k: k for k in ("video", "subtitles", "script", "metadata")}}, open(os.path.join(pk, "package.json"), "w"))
        os.environ["QUALITY_RECORD_KEY"] = KEY
        dec = os.path.join(self.d, "dec.json")
        # bağlar yapay (a*64) olduğundan enforce engeller, shadow yayını etkilemez ama kararı kaydeder
        self.assertEqual(qp.main(["--record", rp, "--package", pk, "--mode", "enforce", "--decision-out", dec]), 1)
        self.assertEqual(qp.main(["--record", rp, "--package", pk, "--mode", "shadow", "--decision-out", dec]), 0)
        d = json.load(open(dec)); self.assertTrue(d["would_block"]); self.assertEqual(d["mode"], "shadow")

    def test_cli_invalid_env_mode(self):
        os.environ["QUALITY_GATE_MODE"] = "bogus"
        try:
            self.assertEqual(qp.main(["--record", "x"]), 2)
        finally:
            del os.environ["QUALITY_GATE_MODE"]

    def test_cli_gate_crash_policy(self):
        os.environ["QUALITY_RECORD_KEY"] = KEY
        bad = tempfile.mkdtemp()  # package.json yok -> kapı hatası
        rp = os.path.join(bad, "r.json"); qp.save_json(signed(self.v), rp)
        self.assertEqual(qp.main(["--record", rp, "--package", bad, "--mode", "shadow"]), 0)
        self.assertEqual(qp.main(["--record", rp, "--package", bad, "--mode", "enforce"]), 1)


if __name__ == "__main__":
    unittest.main()
