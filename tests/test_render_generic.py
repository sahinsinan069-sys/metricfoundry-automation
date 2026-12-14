import os, subprocess, tempfile, unittest
from helpers import *
import whisper_script_match as w


def sc(**kw):
    s = jload(os.path.join(ROOT, "examples", "scenario_short.json")); s.update(kw); return s


class T(unittest.TestCase):
    def test_validate_ok_and_errors(self):
        self.assertEqual(rg.validate_scenario(sc())[0], [])
        bad = sc(); bad["scenes"][0]["type"] = "nope"; bad["scenes"][1]["id"] = "s1"; bad["format"] = "square"
        e = " ".join(rg.validate_scenario(bad)[0]); self.assertIn("bilinmeyen type", e); self.assertIn("tekrar", e); self.assertIn("format", e)
        self.assertTrue(rg.validate_scenario({"scenes": []})[0]); self.assertTrue(rg.validate_scenario("x")[0])

    def test_data_validation(self):
        s = sc(); s["scenes"][2]["data"] = {"labels": ["a"], "values": [1, 2]}
        self.assertIn("labels/values", " ".join(rg.validate_scenario(s)[0]))
        s = sc(); s["scenes"][1]["data"] = {"nodes": ["only"]}; self.assertIn("nodes", " ".join(rg.validate_scenario(s)[0]))

    def test_length_warnings(self):
        self.assertTrue(rg.validate_scenario(sc(format="long"))[1])

    def test_render_outputs_consistent(self):
        d = base_package(); mf = jload(os.path.join(d, "render_manifest.json"))
        self.assertEqual(mf["video_sha256"], qp.sha256_file(os.path.join(d, "video.mp4")))
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", os.path.join(d, "video.mp4")], capture_output=True, text=True).stdout)
        self.assertAlmostEqual(dur, 11.0, delta=0.5)
        self.assertEqual([s["id"] for s in mf["scenes"]], ["s1", "s2", "s3"]); self.assertTrue(all(s["elements"] for s in mf["scenes"]))
        self.assertEqual(mf["size"], [180, 320])

    def test_subtitles_match_script_and_timing(self):
        d = base_package(); cues = w.parse_srt(open(os.path.join(d, "subtitles.srt"), encoding="utf-8").read())
        self.assertEqual(w.word_error_rate(open(os.path.join(d, "script.txt"), encoding="utf-8").read(), " ".join(c["text"] for c in cues)), 0)
        self.assertTrue(all(a["end"] <= b["start"] + 1e-6 for a, b in zip(cues, cues[1:])))
        self.assertLessEqual(cues[-1]["end"], 11.0)

    def test_all_scene_types_and_camera_moves(self):
        s = sc(); s["scenes"] = [
            {"id": "a", "type": "bullets", "duration": 1, "narration": "x", "camera": {"move": "zoom_out", "amount": 0.1}, "data": {"title": "T", "items": ["one", "two long item here"]}},
            {"id": "b", "type": "cycle", "duration": 1, "narration": "y", "camera": {"move": "pan_left", "amount": 0.1}, "data": {"nodes": ["A", "B", "C", "D"]}},
            {"id": "c", "type": "callout", "duration": 1, "narration": "z", "data": {"text": "Remember this"}}]
        d = tempfile.mkdtemp(); rg.render(s, d, size=(180, 320)); self.assertTrue(os.path.getsize(os.path.join(d, "video.mp4")) > 1000)

    def test_long_format_is_landscape(self):
        s = sc(format="long"); d = tempfile.mkdtemp(); rg.render(s, d, size=(320, 180))
        self.assertEqual(jload(os.path.join(d, "render_manifest.json"))["size"], [320, 180])
        self.assertEqual(rg.SIZES["long"], (1920, 1080)); self.assertEqual(rg.SIZES["short"], (1080, 1920))

    def test_invalid_scenario_raises(self):
        with self.assertRaises(ValueError):
            rg.render(sc(format="x"), tempfile.mkdtemp())

    def test_audio_sets_scene_duration(self):
        ad = tempfile.mkdtemp(); subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5", os.path.join(ad, "a.wav")], check=True)
        s = sc(); s["scenes"] = [dict(s["scenes"][0], audio="a.wav", duration=9)]
        d = tempfile.mkdtemp(); r = rg.render(s, d, size=(180, 320), audio_dir=ad)
        self.assertAlmostEqual(r["duration"], 1.8, delta=0.05)

    def test_camera_frame_keeps_size(self):
        from PIL import Image
        im = Image.new("RGB", (100, 60))
        for m in rg.CAMERA_MOVES:
            self.assertEqual(rg.camera_frame(im, m, 0.1, 0.5).size, (100, 60))

    def test_new_content_needs_no_new_python(self):
        s = sc(video_id="another-topic"); s["scenes"] = [dict(s["scenes"][0], data={"title": "Planetary Gears"})]
        d = tempfile.mkdtemp(); rg.render(s, d, size=(180, 320)); self.assertEqual(jload(os.path.join(d, "package.json"))["video_id"], "another-topic")


if __name__ == "__main__":
    unittest.main()
