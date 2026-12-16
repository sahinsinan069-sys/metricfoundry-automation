import unittest
from datetime import datetime, timezone
from publish_slots import next_audience_slots, next_slots

class AudienceSlotsTests(unittest.TestCase):
    def test_winter(self):
        now=datetime(2026,12,16,18,14,tzinfo=timezone.utc)
        self.assertEqual(next_audience_slots(now,"long"),["2026-12-16T23:00:00Z","2026-12-17T23:00:00Z","2026-12-18T23:00:00Z"])
        self.assertEqual(next_audience_slots(now,"short"),["2026-12-16T23:00:00Z","2026-12-17T17:00:00Z","2026-12-17T23:00:00Z"])
    def test_summer(self):
        now=datetime(2026,7,1,12,tzinfo=timezone.utc)
        self.assertEqual(next_audience_slots(now,"long",1),["2026-07-01T22:00:00Z"])
    def test_dst_transition(self):
        now=datetime(2026,3,7,12,tzinfo=timezone.utc)
        self.assertEqual(next_audience_slots(now,"long",2),["2026-03-07T23:00:00Z","2026-03-08T22:00:00Z"])
    def test_cutoff(self):
        now=datetime(2026,12,16,22,30,tzinfo=timezone.utc)
        self.assertEqual(next_audience_slots(now,"long",1),["2026-12-17T23:00:00Z"])
    def test_legacy_unchanged(self):
        now=datetime(2026,12,16,18,14,tzinfo=timezone.utc)
        self.assertEqual(next_slots(now),["2026-12-16T20:00:00Z","2026-12-17T11:00:00Z","2026-12-17T16:00:00Z"])
    def test_invalid(self):
        with self.assertRaises(ValueError): next_audience_slots(datetime(2026,1,1))
        with self.assertRaises(ValueError): next_audience_slots(video_format="other")
        with self.assertRaises(ValueError): next_audience_slots(limit=0)
