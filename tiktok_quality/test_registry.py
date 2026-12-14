import json,unittest
from pathlib import Path
from tiktok_v4.gate import evaluate
class RegistryTests(unittest.TestCase):
 def test_ten_unique_historical_locks(self):
  d=json.loads(Path("tiktok_quality/delivery_ledger.json").read_text())
  self.assertFalse(d["automatic_publish"]);self.assertEqual(len(d["history"]),10);self.assertEqual(len({x["platform_post_id"] for x in d["history"]}),10)
  for x in d["history"]:
   self.assertTrue(x["dedup_lock"])
   self.assertEqual(evaluate({"original_post_id":x["platform_post_id"]}, {})["decision"],"BLOCK")
 def test_platform_isolation(self):
  d=json.loads(Path("tiktok_quality/platform_registry.json").read_text())
  self.assertEqual(d["platforms"]["youtube"]["queue"],"production/editorial-queue.json")
  self.assertFalse(d["platforms"]["tiktok"]["automatic_publish"])
  self.assertNotEqual(d["platforms"]["youtube"]["queue"],d["platforms"]["tiktok"]["queue"])
