"""Unit tests for user_auth.py covering every class and method."""

import unittest

from user_auth import UserProfile, UserStore


class TestUserAuth(unittest.TestCase):
    """Tests for UserProfile serialization and UserStore persistence."""

    def setUp(self) -> None:
        self.store = UserStore(db_path=":memory:")

    def tearDown(self) -> None:
        self.store.close()

    def test_demo_user_seeded_and_to_dict(self) -> None:
        """Verify demo user is seeded and UserProfile.to_dict omits secrets."""
        demo = self.store.get_by_username("dj_demo")
        self.assertIsNotNone(demo)
        assert isinstance(demo, UserProfile)
        payload = demo.to_dict()
        self.assertEqual(payload["username"], "dj_demo")
        self.assertNotIn("password_hash", payload)

    def test_register_user_and_validation(self) -> None:
        """Verify valid registration succeeds and duplicate/invalid inputs fail."""
        created = self.store.register_user(
            username="dj_nova",
            email="nova@example.com",
            password="securepassword",
            display_name="Nova Mix",
            favorite_genre="Synthwave",
            bio="80s analog grooves",
        )
        self.assertEqual(created.username, "dj_nova")
        self.assertEqual(created.favorite_genre, "Synthwave")

        with self.assertRaises(ValueError):
            self.store.register_user("ab", "a@b.com", "password123")
        with self.assertRaises(ValueError):
            self.store.register_user("valid_user", "bademail", "password123")
        with self.assertRaises(ValueError):
            self.store.register_user("valid_user", "v@example.com", "123")
        with self.assertRaises(ValueError):
            self.store.register_user("dj_nova", "other@example.com", "password123")

    def test_authenticate(self) -> None:
        """Verify login works with username or email and rejects bad password."""
        self.store.register_user("alex_dj", "alex@example.com", "pass1234")
        by_user = self.store.authenticate("alex_dj", "pass1234")
        by_email = self.store.authenticate("alex@example.com", "pass1234")
        bad_pw = self.store.authenticate("alex_dj", "wrong")
        self.assertIsNotNone(by_user)
        self.assertIsNotNone(by_email)
        self.assertIsNone(bad_pw)

    def test_get_by_id_update_profile_and_list_users(self) -> None:
        """Verify lookup by ID, profile updates, and user listing."""
        created = self.store.register_user("mira_dj", "mira@example.com", "pass1234")
        fetched = self.store.get_by_id(created.user_id)
        self.assertIsNotNone(fetched)
        self.assertIsNone(self.store.get_by_id(99999))

        updated = self.store.update_profile(
            created.user_id,
            display_name="Mira Pulse",
            bio="Updated bio",
            favorite_genre="Deep House",
            default_preset_id="sunrise-euphoria",
            avatar_color="#00d4ff",
        )
        self.assertIsNotNone(updated)
        assert updated is not None
        self.assertEqual(updated.display_name, "Mira Pulse")
        self.assertEqual(updated.default_preset_id, "sunrise-euphoria")
        self.assertIsNone(self.store.update_profile(99999, display_name="Nobody"))

        users = self.store.list_users()
        self.assertGreaterEqual(len(users), 2)


if __name__ == "__main__":
    unittest.main()
