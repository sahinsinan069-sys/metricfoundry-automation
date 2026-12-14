import os, random, subprocess, tempfile, unittest
from helpers import *
import visual_sampling as vs


def good_frame(video, t):
    random.seed(int(t * 1000)); return bytes(random.randrange(30, 220) for _ in range(vs.FW * vs.FH))


def black_frame(video, t):
    return bytes(vs.FW * vs.FH)


def codes(r):
    return {f["code"] for f in r["evidence"]["findings"]}


class T(unittest.TestCase):
    def setUp(self):
        self.d = base_package()
        self.sc = jload(os.path.join(self.d, "scenario.json")); self.mf = jload(os.path.join(self.d, "render_manifest.json"))
        self.v = os.path.join(self.d, "video.mp4"); self.sha = qp.sha256_file(self.v)

    def chk(self, **kw):
        a = dict(video=self.v, scenario=self.sc, manifest=self.mf, video_sha256=self.sha, frame_provider=good_frame, duration_provider=lambda v: self.mf["duration"])
        a.update(kw); return vs.check(**a)

    def test_fake_frames_pass(self):
        self.assertEqual(self.chk()["status"], "PASSED")

    def test_no_manifest_not_run(self):
        self.assertEqual(self.chk(manifest=None)["status"], "NOT_RUN")

    def test_black_frames_fail(self):
        r = self.chk(frame_provider=black_frame); self.assertEqual(r["status"], "FAILED"); self.assertIn("BLACK_FRAME", codes(r))

    def test_unreadable_frames(self):
        self.assertIn("FRAME_UNREADABLE", codes(self.chk(frame_provider=lambda v, t: None)))

    def test_manifest_other_video(self):
        r = self.chk(video_sha256="0" * 64); self.assertEqual(r["status"], "FAILED"); self.assertIn("MANIFEST_VIDEO_MISMATCH", codes(r))

    def test_scene_id_and_timing_mismatch(self):
        mf = json.loads(json.dumps(self.mf)); mf["scenes"][1]["start"] += 1.0
        self.assertIn("SCENE_TIMING_MISMATCH", codes(self.chk(manifest=mf)))
        mf["scenes"][0]["id"] = "zzz"; self.assertIn("SCENE_ID_MISMATCH", codes(self.chk(manifest=mf)))

    def test_scene_without_elements(self):
        mf = json.loads(json.dumps(self.mf)); mf["scenes"][0]["elements"] = []
        self.assertIn("SCENE_NO_VISUAL", codes(self.chk(manifest=mf)))

    def test_duration_mismatch(self):
        self.assertIn("DURATION_MISMATCH", codes(self.chk(duration_provider=lambda v: 99.0)))

    def test_real_ffmpeg_on_rendered_video(self):
        r = vs.check(self.v, self.sc, self.mf, self.sha)
        self.assertEqual(r["status"], "PASSED", r["evidence"]["findings"])

    def test_real_ffmpeg_black_video_fails(self):
        out = os.path.join(tempfile.mkdtemp(), "black.mp4")
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=black:s=180x320:r=10:d={self.mf['duration']}", "-pix_fmt", "yuv420p", out], check=True)
        mf = dict(self.mf, video_sha256=qp.sha256_file(out))
        r = vs.check(out, self.sc, mf, mf["video_sha256"]); self.assertEqual(r["status"], "FAILED"); self.assertIn("BLACK_FRAME", codes(r))


if __name__ == "__main__":
    unittest.main()
