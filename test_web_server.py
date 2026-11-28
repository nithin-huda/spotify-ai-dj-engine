"""Unit tests for web_server.py covering pages, auth, profile, and APIs."""

import unittest

from dj_queue_engine import DjQueueEngine
from user_auth import UserStore
from web_server import create_app


class TestWebServer(unittest.TestCase):
    """Integration-level unit tests using Flask's built-in test client."""

    def setUp(self) -> None:
        self.engine = DjQueueEngine(db_path=":memory:")
        self.users = UserStore(db_path=":memory:")
        self.app = create_app(
            engine=self.engine, user_store=self.users, start_ticker=False
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.engine.close()
        self.users.close()

    def test_pages_and_health(self) -> None:
        """Verify all HTML pages and /api/health endpoint respond cleanly."""
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/login").status_code, 200)
        self.assertEqual(self.client.get("/register").status_code, 200)
        self.assertEqual(self.client.get("/library").status_code, 200)
        self.assertEqual(self.client.get("/analytics").status_code, 200)

        # Unauthenticated /profile redirects to /login.
        res_prof_anon = self.client.get("/profile")
        self.assertEqual(res_prof_anon.status_code, 302)
        self.assertIn("/login", res_prof_anon.location)

        res_health = self.client.get("/api/health")
        self.assertEqual(res_health.status_code, 200)
        self.assertEqual(res_health.get_json()["status"], "ok")

    def test_auth_register_login_profile_and_logout(self) -> None:
        """Verify full account lifecycle: register, profile, logout, login."""
        self.assertEqual(self.client.get("/api/profile").status_code, 401)
        self.assertFalse(self.client.get("/api/auth/me").get_json()["authenticated"])

        res_reg = self.client.post(
            "/api/auth/register",
            json={
                "username": "dj_test",
                "email": "djtest@example.com",
                "password": "password123",
                "display_name": "DJ Test",
                "favorite_genre": "Synthwave",
            },
        )
        self.assertEqual(res_reg.status_code, 201)
        self.assertTrue(res_reg.get_json()["authenticated"])

        # Authenticated /profile HTML and /api/profile succeed.
        self.assertEqual(self.client.get("/profile").status_code, 200)
        res_prof = self.client.get("/api/profile")
        self.assertEqual(res_prof.status_code, 200)
        self.assertEqual(res_prof.get_json()["user"]["username"], "dj_test")

        res_upd = self.client.put(
            "/api/profile",
            json={"display_name": "DJ Test Pro", "default_preset_id": "focus-flow"},
        )
        self.assertEqual(res_upd.status_code, 200)
        self.assertEqual(res_upd.get_json()["user"]["display_name"], "DJ Test Pro")

        self.client.post("/api/auth/logout")
        self.assertFalse(self.client.get("/api/auth/me").get_json()["authenticated"])

        res_bad_login = self.client.post(
            "/api/auth/login",
            json={"identifier": "dj_test", "password": "wrong"},
        )
        self.assertEqual(res_bad_login.status_code, 401)

        res_login = self.client.post(
            "/api/auth/login",
            json={
                "identifier": "dj_test",
                "password": "password123",
                "apply_default_preset": True,
            },
        )
        self.assertEqual(res_login.status_code, 200)
        self.assertEqual(self.engine.active_preset_id, "focus-flow")

    def test_state_catalog_and_analytics(self) -> None:
        """Verify /api/state, /api/catalog, compatibility, and overview."""
        res_state = self.client.get("/api/state")
        self.assertEqual(res_state.status_code, 200)
        self.assertIn("queue", res_state.get_json())

        res_cat = self.client.get("/api/catalog?genre=Melodic%20House&q=Telemetry")
        self.assertEqual(res_cat.status_code, 200)
        self.assertEqual(len(res_cat.get_json()["tracks"]), 1)

        res_comp = self.client.get(
            "/api/analytics/compatibility?source=trk-01&target=trk-02"
        )
        self.assertEqual(res_comp.status_code, 200)
        self.assertGreater(res_comp.get_json()["compatibility_score"], 80)

        res_overview = self.client.get("/api/analytics/overview")
        self.assertEqual(res_overview.status_code, 200)
        self.assertIn("matrix", res_overview.get_json())

    def test_deck_endpoints(self) -> None:
        """Verify play-pause, seek, load, next, and adaptive skip endpoints."""
        res_play = self.client.post("/api/deck/play-pause", json={"playing": True})
        self.assertTrue(res_play.get_json()["deck"]["is_playing"])

        res_seek = self.client.post("/api/deck/seek", json={"position_sec": 45})
        self.assertEqual(res_seek.get_json()["deck"]["playback_position_sec"], 45.0)

        res_load = self.client.post("/api/deck/load", json={"track_id": "trk-09"})
        self.assertEqual(res_load.status_code, 200)
        self.assertEqual(
            res_load.get_json()["deck"]["current_track"]["track_id"], "trk-09"
        )

        self.assertEqual(self.client.post("/api/deck/next").status_code, 200)
        self.assertEqual(self.client.post("/api/deck/skip").status_code, 200)

    def test_vibe_feedback_and_queue_endpoints(self) -> None:
        """Verify preset, target sliders, boost, inject, lock, move, and remove."""
        self.assertEqual(
            self.client.post(
                "/api/vibe/preset", json={"preset_id": "peak-hour-club"}
            ).status_code,
            200,
        )
        res_targets = self.client.post(
            "/api/vibe/targets",
            json={"target_energy": 0.75, "target_bpm": 122},
        )
        self.assertEqual(res_targets.get_json()["vibe"]["target_bpm"], 122.0)

        self.assertEqual(
            self.client.post("/api/feedback/boost", json={}).status_code, 200
        )
        self.assertEqual(
            self.client.post(
                "/api/queue/inject", json={"track_id": "trk-10", "position": 0}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/api/queue/lock", json={"track_id": "trk-10"}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/api/queue/move", json={"track_id": "trk-10", "direction": 1}
            ).status_code,
            200,
        )
        self.assertEqual(
            self.client.post(
                "/api/queue/remove", json={"track_id": "trk-10"}
            ).status_code,
            200,
        )
        self.assertEqual(self.client.post("/api/queue/regenerate").status_code, 200)


if __name__ == "__main__":
    unittest.main()
