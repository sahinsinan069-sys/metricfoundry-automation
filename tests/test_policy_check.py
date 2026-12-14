import json, unittest
from helpers import *
import policy_check as pc

UNVERIFIED_POL = jload(os.path.join(ROOT, "config", "platform_policy.json"))
# Synthetic verified configuration for unit tests only.
POL = dict(UNVERIFIED_POL, last_verified="test-fixture")
META = {"title": "T", "description": "d", "tags": ["a"], "format": "short", "duration_s": 30, "made_for_kids": False,
        "contains_realistic_synthetic": False, "synthetic_disclosure": False}
ASSETS = {"assets": [{"id": "a1", "type": "code", "license": "own-created"}]}


def codes(r):
    return {f["code"] for f in r["evidence"]["findings"]}


class T(unittest.TestCase):
    def test_pass_and_limits_flag(self):
        r = pc.check(META, ASSETS, POL); self.assertEqual(r["status"], "PASSED"); self.assertTrue(r["evidence"]["platform_limits_verified"])

    def test_unverified_policy_blocks(self):
        r = pc.check(META, ASSETS, dict(POL, last_verified=None))
        self.assertEqual(r["status"], "NOT_RUN")
        self.assertIn("UNVERIFIED_PLATFORM_POLICY", codes(r))

    def test_empty_assets_blocks(self):
        self.assertEqual(pc.check(META, {"assets": []}, POL)["status"], "NOT_RUN")

    def test_not_run_without_inputs(self):
        self.assertEqual(pc.check(META, None, POL)["status"], "NOT_RUN"); self.assertEqual(pc.check(None, ASSETS, POL)["status"], "NOT_RUN")

    def test_license_missing_and_not_allowed(self):
        for lic, code in (("", "LICENSE_MISSING"), ("All-Rights-Reserved", "LICENSE_NOT_ALLOWED")):
            r = pc.check(META, {"assets": [{"id": "m", "type": "music", "license": lic, "source_url": "https://x"}]}, POL)
            self.assertEqual(r["status"], "FAILED"); self.assertIn(code, codes(r))

    def test_attribution(self):
        a = {"assets": [{"id": "m", "type": "music", "license": "CC-BY-4.0", "source_url": "https://x", "attribution_text": "Music by X"}]}
        self.assertIn("ATTRIBUTION_MISSING", codes(pc.check(META, a, POL)))
        self.assertEqual(pc.check(dict(META, description="Music by X"), a, POL)["status"], "PASSED")

    def test_synthetic(self):
        self.assertIn("SYNTHETIC_DISCLOSURE_MISSING", codes(pc.check(dict(META, contains_realistic_synthetic=True), ASSETS, POL)))
        self.assertIn("SYNTHETIC_FLAGS_UNSET", codes(pc.check({k: v for k, v in META.items() if k != "synthetic_disclosure"}, ASSETS, POL)))
        self.assertEqual(pc.check(dict(META, contains_realistic_synthetic=True, synthetic_disclosure=True), ASSETS, POL)["status"], "PASSED")

    def test_limits(self):
        r = pc.check(dict(META, title="x" * 101, description="d" * 5001, tags=["t" * 501], duration_s=999), ASSETS, POL)
        self.assertTrue({"TITLE_LENGTH", "DESCRIPTION_LENGTH", "TAGS_LENGTH", "SHORT_TOO_LENGTH" if False else "SHORT_TOO_LONG"} <= codes(r))

    def test_kids_flag_and_source(self):
        self.assertIn("MADE_FOR_KIDS_UNSET", codes(pc.check({k: v for k, v in META.items() if k != "made_for_kids"}, ASSETS, POL)))
        a = {"assets": [{"id": "i", "type": "image", "license": "CC0"}]}
        self.assertIn("ASSET_SOURCE_MISSING", codes(pc.check(META, a, POL)))


if __name__ == "__main__":
    unittest.main()
