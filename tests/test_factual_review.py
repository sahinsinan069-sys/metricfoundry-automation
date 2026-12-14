import os, shutil, tempfile, unittest
from helpers import *
import factual_review as fr


def claim(**kw):
    d = base_package()
    c = jload(os.path.join(d, "claims.json"))["claims"][0]; c.update(kw); return c


class T(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp(); shutil.rmtree(self.d); shutil.copytree(base_package(), self.d)

    def run_check(self, claims, script="Gearboxes trade speed for torque."):
        return fr.check({"claims": claims}, script, self.d)

    def codes(self, r):
        return {f["code"] for f in r["evidence"]["findings"]}

    def test_pass(self):
        r = self.run_check([claim()]); self.assertEqual(r["status"], "PASSED")
        self.assertEqual(r["evidence"]["verification_level"], "excerpt_consistency")

    def test_no_claims_not_run(self):
        self.assertEqual(fr.check(None, "x", self.d)["status"], "NOT_RUN")
        self.assertEqual(fr.check({"claims": []}, "x", self.d)["status"], "NOT_RUN")

    def test_fabricated_excerpt_critical(self):
        c = claim(); c["sources"][0]["excerpt"] = "gearboxes violate physics"
        r = self.run_check([c]); self.assertEqual(r["status"], "FAILED"); self.assertIn("EXCERPT_NOT_IN_SNAPSHOT", self.codes(r))

    def test_snapshot_hash_mismatch(self):
        open(os.path.join(self.d, "sources", "src1.txt"), "a").write(" tampered")
        r = self.run_check([claim()]); self.assertIn("SNAPSHOT_HASH_MISMATCH", self.codes(r))

    def test_snapshot_missing_and_traversal(self):
        c = claim(); c["sources"][0]["snapshot_file"] = "../../etc/passwd"
        self.assertIn("SNAPSHOT_MISSING", self.codes(self.run_check([c])))

    def test_number_not_supported(self):
        c = claim(text="Gearboxes trade speed for torque at 95 percent."); r = self.run_check([c], "x")
        self.assertIn("NUMBER_NOT_SUPPORTED", self.codes(r))

    def test_script_number_unclaimed(self):
        r = self.run_check([claim()], "Gearboxes trade speed for torque with 7 gears."); self.assertIn("SCRIPT_NUMBER_UNCLAIMED", self.codes(r))
        self.assertEqual(r["status"], "FAILED")

    def test_high_risk_needs_two_sources_and_reviewer(self):
        r = self.run_check([claim(risk="high")]); self.assertTrue({"TOO_FEW_SOURCES", "HIGH_RISK_NO_REVIEWER"} <= self.codes(r))

    def test_mirrored_snapshot_is_not_independent_evidence(self):
        c = claim(risk="high", reviewed_by="fixture")
        mirror = dict(c["sources"][0], url="https://another.example.org/mirror")
        c["sources"].append(mirror)
        r = self.run_check([c])
        self.assertEqual(r["status"], "FAILED")
        self.assertIn("INSUFFICIENT_VALID_SOURCES", self.codes(r))

    def test_duplicate_claim_id_is_rejected(self):
        c = claim()
        self.assertIn("INVALID_CLAIM", self.codes(self.run_check([c, c])))

    def test_https_required(self):
        c = claim(); c["sources"][0]["url"] = "http://x"; self.assertIn("SOURCE_NOT_HTTPS", self.codes(self.run_check([c])))

    def test_unregistered_nonnumeric_statement(self):
        r=self.run_check([claim()], "Gearboxes trade speed for torque. Magnets generate unlimited energy.")
        self.assertIn("SCRIPT_STATEMENT_UNCLAIMED",self.codes(r))

    def test_negation_conflict(self):
        c=claim(text="Gearboxes do not trade speed for torque.")
        r=self.run_check([c],c["text"])
        self.assertIn("CLAIM_NEGATION_CONFLICT",self.codes(r))

    def test_subdomains_grouped(self):
        self.assertEqual(fr.domain_group("a.example.org"),fr.domain_group("b.example.org"))
        self.assertEqual(fr.domain_group("a.example.co.uk"),fr.domain_group("b.example.co.uk"))

    def test_number_normalization(self):
        self.assertEqual(fr.numbers("1,200 and 3,5 and 2026."), {"1200", "3.5", "2026"})


if __name__ == "__main__":
    unittest.main()
