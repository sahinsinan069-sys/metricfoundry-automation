import os,sys,unittest
sys.path.insert(0,os.path.join(os.path.dirname(__file__),"..","production"))
from caption_timing import groups,minimum_seconds,allocate
class CaptionTimingTests(unittest.TestCase):
    def test_character_weight(self):
        c=["A short line","Longer words require extra reading time"]
        out=allocate(c,3,4)
        self.assertAlmostEqual(out[0][0],3)
        self.assertAlmostEqual(out[-1][1],7)
        for a,b,s in out:self.assertLessEqual(len(s)/(b-a),18.5+1e-8)
    def test_fail_fast(self):
        with self.assertRaises(ValueError):allocate(["Too many characters"],0,.1)
    def test_group_limits(self):
        c=groups("The quick brown fox jumps over the lazy dog",max_words=3,max_chars=20)
        self.assertTrue(all(len(s)<=20 and len(s.split())<=3 for s in c))
        self.assertEqual(" ".join(c),"The quick brown fox jumps over the lazy dog")
    def test_minimum_duration(self):
        self.assertGreaterEqual(minimum_seconds(["a"]),.36)
