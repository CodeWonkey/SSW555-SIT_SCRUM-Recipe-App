import unittest

from app import create_app
from app.models import Ingredient, Recipe
from app.services.recipes import RecipeService
from app.services.users import UserService


class CookingTimerWebTests(unittest.TestCase):
    def setUp(self):
        self.recipes = RecipeService([
            Recipe(
                id="r1",
                title="Boiled Eggs",
                ingredients=[Ingredient("Eggs", 2, "whole")],
                steps=["Bring water to a boil", "Simmer for 7 minutes"],
                servings=1,
            )
        ])
        self.users = UserService()
        self.user = self.users.register(
            name="Test Cook",
            email="cook@example.com",
            password="password123",
        )
        self.app = create_app(self.recipes, self.users)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.user.id
            sess["user_name"] = self.user.name

    def test_recipe_detail_renders_cooking_timer_controls(self):
        response = self.client.get("/recipes/r1")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Cooking Timer", response.data)
        self.assertIn(b'id="timer-minutes"', response.data)
        self.assertIn(b'id="timer-seconds"', response.data)
        self.assertIn(b'id="timer-display"', response.data)
        self.assertIn(b'id="timer-start"', response.data)
        self.assertIn(b'id="timer-pause"', response.data)
        self.assertIn(b'id="timer-reset"', response.data)
        self.assertIn(b"js/cooking_timer.js", response.data)

    def test_cooking_timer_script_is_served(self):
        response = self.client.get("/static/js/cooking_timer.js")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"initCookingTimer", response.data)

    def test_anonymous_visitor_is_redirected_to_login(self):
        anon_client = self.app.test_client()
        response = anon_client.get("/recipes/r1")
        self.assertEqual(response.status_code, 302)


if __name__ == "__main__":
    unittest.main()