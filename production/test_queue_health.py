import unittest
from queue_health import inventory

class InventoryTests(unittest.TestCase):
    def test_empty(self):
        self.assertEqual(inventory({"items":[]})["shortfall"],9)

    def test_artifacts(self):
        item={"status":"rendered_technical_qc_pass","artifact_id":1,"run_id":2}
        self.assertEqual(inventory({"items":[item]})["usable_stock"],1)
        self.assertEqual(inventory({"items":[dict(item,youtube_id="published"),dict(item,format="long"),dict(item,artifact_id=None)]})["usable_stock"],0)

    def test_missing_renderer(self):
        self.assertEqual(inventory({"items":[{"status":"planned","renderer":"render_nonexistent_fixture.py"}]})["usable_stock"],0)
