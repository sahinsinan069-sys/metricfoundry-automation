import unittest
from tiktok_v4.gate import evaluate, REVIEW_FIELDS
class GateTests(unittest.TestCase):
 def setUp(self):
  self.i={"candidate_sha256":"a"*64}
  self.r={"video_sha256":"a"*64,"technical_pass":True,"asr_pass":True,"voice_license_verified":True}
  self.h={"video_sha256":"a"*64,"scores":REVIEW_FIELDS,"critical_defects":[],"reviewer":"fixture"}
  self.a={"platform":"TIKTOK","video_sha256":"a"*64,"approved":True}
 def test_allow_fixture(self):self.assertEqual(evaluate(self.i,self.r,self.h,self.a)["decision"],"ALLOW")
 def test_existing(self):self.assertEqual(evaluate(dict(self.i,original_post_id="x"),self.r,self.h,self.a)["decision"],"BLOCK")
 def test_stale(self):self.assertEqual(evaluate(self.i,dict(self.r,video_sha256="bad"),self.h,self.a)["decision"],"BLOCK")
 def test_missing(self):self.assertEqual(evaluate(self.i,self.r)["decision"],"BLOCK")
 def test_bad_license(self):self.assertEqual(evaluate(self.i,dict(self.r,voice_license_verified=False),self.h,self.a)["decision"],"BLOCK")
 def test_critical(self):self.assertEqual(evaluate(self.i,self.r,dict(self.h,critical_defects=["bad"]),self.a)["decision"],"BLOCK")
 def test_other_platform(self):self.assertEqual(evaluate(self.i,self.r,self.h,dict(self.a,platform="YOUTUBE"))["decision"],"BLOCK")
