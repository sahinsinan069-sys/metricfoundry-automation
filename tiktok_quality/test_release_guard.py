import unittest
from datetime import datetime,timezone,timedelta
from tiktok_quality.release_guard import decision
from tiktok_v4.gate import REVIEW_FIELDS
class GuardTests(unittest.TestCase):
 def setUp(self):
  self.now=datetime(2026,12,15,tzinfo=timezone.utc)
  self.i={"topic":"new-topic","candidate_sha256":"a"*64,"account_id":"a","draft_revision":"r"}
  self.r={"video_sha256":"a"*64,"technical_pass":True,"asr_pass":True,"voice_license_verified":True,"evidence_sha256":"b"*64}
  self.h={"video_sha256":"a"*64,"scores":REVIEW_FIELDS,"critical_defects":[],"reviewer":"fixture","evidence_sha256":"b"*64}
  self.a={"platform":"TIKTOK","approved":True,"video_sha256":"a"*64,"account_id":"a","draft_revision":"r","topic":"new-topic","evidence_sha256":"b"*64,"approved_at":self.now.isoformat()}
  self.l={"platform":"TIKTOK","automatic_publish":True,"history":[]}
 def check(self):return decision(self.i,self.r,self.l,self.h,self.a,self.now)
 def test_allow_fixture(self):self.assertEqual(self.check()["decision"],"ALLOW")
 def test_disabled(self):self.l["automatic_publish"]=False;self.assertEqual(self.check()["decision"],"BLOCK")
 def test_alias_topic_lock(self):self.l["history"]=[{"topic":"New Topic","platform_post_id":"123"}];self.assertEqual(self.check()["decision"],"BLOCK")
 def test_hash_reuse(self):self.l["history"]=[{"topic":"old","platform_post_id":"123","candidate_sha256":"a"*64}];self.assertEqual(self.check()["decision"],"BLOCK")
 def test_bad_hash(self):self.i["candidate_sha256"]="a";self.assertEqual(self.check()["decision"],"BLOCK")
 def test_stale_revision(self):self.a["draft_revision"]="old";self.assertEqual(self.check()["decision"],"BLOCK")
 def test_other_account(self):self.a["account_id"]="other";self.assertEqual(self.check()["decision"],"BLOCK")
 def test_changed_evidence(self):self.r["evidence_sha256"]="c"*64;self.assertEqual(self.check()["decision"],"BLOCK")
 def test_old_approval(self):self.a["approved_at"]=(self.now-timedelta(hours=25)).isoformat();self.assertEqual(self.check()["decision"],"BLOCK")
 def test_malformed_scores(self):self.h["scores"]=None;self.assertEqual(self.check()["decision"],"BLOCK")
 def test_invalid_ledger(self):self.l["history"]=[None];self.assertEqual(self.check()["decision"],"BLOCK")
