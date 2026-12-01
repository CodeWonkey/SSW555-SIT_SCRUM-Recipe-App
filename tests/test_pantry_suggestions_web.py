import unittest

from app import create_app
from app.services.recipes import Ingredient, Recipe, RecipeService
from app.services.users import User, UserService
from tests.tests_helpers import sign_in


class PantrySuggestionsWebTests(unittest.TestCase):
    def setUp(self):
        self.service = RecipeService([
            Recipe(
                "pasta", "Tomato Pasta", [
                    Ingredient("Tomatoes", 2, "cups"),
                    Ingredient("Olive oil", 1, "tbsp"),
                ], ["Cook"], servings=2,
            ),
            Recipe(
                "soup", "Tomato Soup", [
                    Ingredient("Tomatoes", 1, "cups"),
                    Ingredient("Water", 500, "ml"),
                    Ingredient("Salt", 1, "tsp"),
                ], ["Simmer"], servings=4,
            ),
            Recipe(
                "salad", "Green Salad", [Ingredient("Lettuce", 1, "head")], ["Mix"], servings=1,
            ),
        ])
        self.users = UserService([
            User("test-user", "Test User", "test@example.com", "unused-hash"),
        ])
        self.client = create_app(self.service, self.users).test_client()
        sign_in(self.client)

    def test_pantry_page_offers_ingredient_entry_and_suggestions_button(self):
        response = self.client.get("/pantry")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Add an ingredient", response.data)
        self.assertIn(b'name="name"', response.data)
        self.assertIn(b"Suggest recipes", response.data)
        self.assertIn(b"/pantry/suggestions", response.data)

    def test_suggestions_show_availability_tags_and_missing_ingredients(self):
        self.client.post("/pantry", data={"name": "Tomatoes", "quantity": "2", "unit": "cups"})
        self.client.post("/pantry", data={"name": "Olive oil", "quantity": "1", "unit": "tbsp"})

        response = self.client.get("/pantry/suggestions")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Ready to make", response.data)
        self.assertIn(b"Missing ingredients", response.data)
        self.assertIn(b"No ingredients available", response.data)
        self.assertIn(b"Missing: Water, Salt", response.data)
        self.assertLess(response.data.index(b"Tomato Pasta"), response.data.index(b"Tomato Soup"))
        self.assertLess(response.data.index(b"Green Salad"), response.data.index(b"Tomato Soup"))

    def test_empty_pantry_marks_recipes_as_unavailable(self):
        response = self.client.get("/pantry/suggestions")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data.count(b"No ingredients available"), 3)
        self.assertNotIn(b"Ready to make", response.data)

    def test_suggestions_require_sign_in(self):
        anonymous = create_app(self.service, self.users).test_client()
        response = anonymous.get("/pantry/suggestions")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])


if __name__ == "__main__":
    unittest.main()
