import unittest
from queue_health import inventory
class InventoryTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(inventory({"items":[]})["shortfall"],9)
    def test_technical_is_not_reviewed(self):
        i={"status":"rendered_technical_qc_pass","artifact_id":1,"run_id":2}
        self.assertEqual(inventory({"items":[i]})["usable_stock"],0)
        self.assertEqual(inventory({"items":[i]})["technical_pending_review"],1)
    def test_reviewed_requires_hash(self):
        i={"status":"audiovisual_review_pass","artifact_id":1,"run_id":2}
        self.assertEqual(inventory({"items":[i]})["usable_stock"],0)
        i["reviewed_video_sha256"]="a"*64
        self.assertEqual(inventory({"items":[i]})["usable_stock"],1)
        self.assertEqual(inventory({"items":[dict(i,youtube_id="published"),dict(i,format="long"),dict(i,artifact_id=None)]})["usable_stock"],0)
    def test_missing_renderer(self):
        self.assertEqual(inventory({"items":[{"status":"planned","renderer":"render_nonexistent_fixture.py"}]})["planned_renderable"],0)
