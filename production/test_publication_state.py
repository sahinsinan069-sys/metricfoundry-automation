import unittest
from publication_state import reconcile_known
class ReconcileTests(unittest.TestCase):
    def test_direct_id_processed_public(self):
        q={"items":[{"id":"x","youtube_id":"v","status":"scheduled_verified","publish_at":"old"}]}
        v={"id":"v","snippet":{"channelId":"c"},"status":{"privacyStatus":"public","uploadStatus":"processed"}}
        reconcile_known(q,{"v":v},"c");self.assertEqual(q["items"][0]["status"],"public_verified");self.assertNotIn("publish_at",q["items"][0])
    def test_missing_or_wrong_channel_does_not_promote(self):
        q={"items":[{"youtube_id":"v","status":"scheduled_verified"}]}
        reconcile_known(q,{},"c")
        reconcile_known(q,{"v":{"id":"v","snippet":{"channelId":"wrong"},"status":{"privacyStatus":"public","uploadStatus":"processed"}}},"c")
        self.assertEqual(q["items"][0]["status"],"scheduled_verified")
    def test_uploaded_not_processed_is_not_promoted(self):
        q={"items":[{"youtube_id":"v","status":"scheduled_verified"}]}
        reconcile_known(q,{"v":{"id":"v","snippet":{"channelId":"c"},"status":{"privacyStatus":"public","uploadStatus":"uploaded"}}},"c")
        self.assertEqual(q["items"][0]["status"],"scheduled_verified")
