import unittest
from studio_intelligence import score_idea, learn
class IntelligenceTests(unittest.TestCase):
    def test_missing(self):
        self.assertIsNone(score_idea({"policy_pass":True,"cost_minor":0})["score"])
    def test_paid(self):
        self.assertFalse(score_idea({"policy_pass":True,"cost_minor":1})["eligible"])
    def test_evidence(self):
        r=score_idea({"policy_pass":True,"cost_minor":0,"evidence":{"demand":{"source":"fixture","observed_at":"2026-12-09","value":80}}})
        self.assertEqual(r["score"],50)
        self.assertEqual(r["coverage_percent"],25)
    def test_learning(self):
        r={"video_id":"one","age_hours":72,"engaged_views":100,"average_view_percentage":80,"channel":"mf","format":"short","niche":"engineering"}
        self.assertEqual(learn([r])[0]["decision"],"insufficient_data")
        self.assertEqual(learn([r]*5)[0]["samples"],1)
        self.assertEqual(learn([dict(r,video_id=str(i),age_hours=80) for i in range(5)])[0]["decision"],"candidate_for_controlled_test")

    def test_null_metrics_do_not_become_zero_or_crash(self):
        r={"video_id":"x","age_hours":72,"engaged_views":None,"average_view_percentage":None}
        self.assertEqual(learn([r,dict(r,age_hours=None)]),[])
