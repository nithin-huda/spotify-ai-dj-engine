"""Unit tests for dj_queue_engine.py covering every class and method."""

import unittest

from dj_queue_engine import DjQueueEngine, QueueItem, VibePreset


class TestDjQueueEngine(unittest.TestCase):
    """Comprehensive tests for queue optimization, steering, and SSE."""

    def setUp(self) -> None:
        self.engine = DjQueueEngine(db_path=":memory:", queue_length=5)

    def tearDown(self) -> None:
        self.engine.close()

    def test_vibe_preset_and_queue_item_to_dict(self) -> None:
        """Verify VibePreset and QueueItem serialize cleanly to dictionaries."""
        preset = VibePreset(
            preset_id="test",
            name="Test",
            description="Desc",
            target_energy=0.7,
            target_valence=0.5,
            target_bpm=120.0,
            harmonic_strictness=0.5,
            seed_track_id="trk-01",
        )
        self.assertEqual(preset.to_dict()["preset_id"], "test")
        first_item: QueueItem = self.engine.queue_items[0]
        serialized = first_item.to_dict()
        self.assertIn("transition_plan", serialized)
        self.assertIn("total_score", serialized)

    def test_apply_vibe_preset(self) -> None:
        """Verify switching presets updates seed track, targets, and queue."""
        self.assertFalse(self.engine.apply_vibe_preset("unknown-preset"))
        self.assertTrue(self.engine.apply_vibe_preset("focus-flow"))
        self.assertEqual(self.engine.active_preset_id, "focus-flow")
        self.assertEqual(self.engine.current_track.track_id, "trk-05")
        self.assertEqual(len(self.engine.queue_items), 5)

    def test_update_vibe_targets(self) -> None:
        """Verify custom vibe sliders clamp and re-rank unlocked queue slots."""
        self.engine.update_vibe_targets(
            target_energy=0.9,
            target_valence=0.8,
            target_bpm=128.0,
            harmonic_strictness=0.55,
        )
        self.assertEqual(self.engine.active_preset_id, "custom")
        self.assertAlmostEqual(self.engine.target_energy, 0.9)
        self.assertAlmostEqual(self.engine.target_bpm, 128.0)

    def test_playback_seek_and_tick(self) -> None:
        """Verify play/pause toggling, seeking, and auto-advance on track end."""
        self.assertTrue(self.engine.toggle_play_pause(True))
        pos = self.engine.seek(self.engine.current_track.duration_sec - 0.5)
        self.assertGreater(pos, 0.0)

        first_id = self.engine.current_track.track_id
        advanced = self.engine.tick(1.0)
        self.assertTrue(advanced)
        self.assertNotEqual(self.engine.current_track.track_id, first_id)

        self.engine.toggle_play_pause(False)
        self.assertFalse(self.engine.tick(1.0))

    def test_load_advance_skip_and_boost(self) -> None:
        """Verify load_track, advance_track, skip_track, and boost_track."""
        self.assertIsNone(self.engine.load_track("missing"))
        loaded = self.engine.load_track("trk-08")
        self.assertIsNotNone(loaded)
        self.assertEqual(self.engine.current_track.track_id, "trk-08")

        boosted = self.engine.boost_track("trk-08")
        self.assertIsNotNone(boosted)
        self.assertIn("trk-08", self.engine.boosted_ids)

        skipped_from = self.engine.current_track.track_id
        next_track = self.engine.skip_track()
        self.assertIn(skipped_from, self.engine.skipped_ids)
        self.assertNotEqual(next_track.track_id, skipped_from)

        history = self.engine.get_feedback_history(limit=5)
        self.assertEqual(len(history), 2)

        advanced = self.engine.advance_track()
        self.assertNotEqual(advanced.track_id, next_track.track_id)

    def test_queue_inject_lock_move_remove_and_regenerate(self) -> None:
        """Verify manual queue injection, locking, moving, and removal."""
        self.assertFalse(self.engine.inject_track("missing"))
        self.assertTrue(self.engine.inject_track("trk-12", position=0))
        self.assertEqual(self.engine.queue_items[0].track.track_id, "trk-12")
        self.assertTrue(self.engine.queue_items[0].locked)

        # Move down then toggle lock
        self.assertTrue(self.engine.move_queue_item("trk-12", 1))
        self.assertEqual(self.engine.queue_items[1].track.track_id, "trk-12")
        self.assertFalse(self.engine.move_queue_item("trk-12", -99))

        lock_state = self.engine.toggle_lock("trk-12")
        self.assertFalse(lock_state)
        self.assertIsNone(self.engine.toggle_lock("missing"))

        self.assertTrue(self.engine.remove_from_queue("trk-12"))
        self.assertFalse(self.engine.remove_from_queue("missing"))
        self.assertEqual(len(self.engine.queue_items), 5)

        regenerated = self.engine.regenerate_queue(preserve_locked=True)
        self.assertEqual(len(regenerated), 5)

    def test_subscribe_unsubscribe_and_get_state(self) -> None:
        """Verify SSE subscriber receives updates and cleans up on unsubscribe."""
        sub = self.engine.subscribe()
        self.engine.toggle_play_pause(True)
        msg = sub.get(timeout=1.0)
        self.assertEqual(msg["event"], "playback_toggled")
        self.assertIn("deck", msg["state"])
        self.engine.unsubscribe(sub)

        snapshot = self.engine.get_state()
        self.assertIn("analytics", snapshot)
        self.assertIn("commentary", snapshot)


if __name__ == "__main__":
    unittest.main()
