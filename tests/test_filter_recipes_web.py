import unittest

from app import create_app
from app.models import Ingredient, Recipe
from app.services.recipes import RecipeService
from app.services.users import UserService


class FilterRecipesWebTests(unittest.TestCase):
    def setUp(self):
        self.recipes = RecipeService([
            Recipe(
                id="r1",
                title="Pancakes",
                ingredients=[Ingredient("Flour", 1, "cup")],
                steps=["Cook on griddle"],
                servings=2,
                tags=["Breakfast", "Quick"],
            ),
            Recipe(
                id="r2",
                title="Garlic Pasta",
                ingredients=[Ingredient("Pasta", 200, "g")],
                steps=["Boil pasta"],
                servings=2,
                tags=["Dinner"],
            ),
            Recipe(
                id="r3",
                title="Roast Chicken",
                ingredients=[Ingredient("Chicken", 1, "lb")],
                steps=["Roast in oven"],
                servings=4,
                tags=["Dinner", "Sunday"],
            ),
        ])
        self.users = UserService()
        self.user = self.users.register(
            name="Test Cook",
            email="cook@example.com",
            password="password123",
        )
        self.user.favorites.append("r2")

        self.app = create_app(self.recipes, self.users)
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user_id"] = self.user.id
            sess["user_name"] = self.user.name

    def test_home_renders_tag_and_favorites_filter_controls(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="tag-filter"', response.data)
        self.assertIn(b'id="favorites-filter"', response.data)
        self.assertIn(b"Dinner", response.data)
        self.assertIn(b"Breakfast", response.data)

    def test_filter_by_tag_shows_only_matching_recipes(self):
        response = self.client.get("/?tag=Dinner")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Garlic Pasta", response.data)
        self.assertIn(b"Roast Chicken", response.data)
        self.assertNotIn(b"Pancakes", response.data)

    def test_filter_by_tag_is_case_insensitive(self):
        response = self.client.get("/?tag=dinner")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Garlic Pasta", response.data)
        self.assertNotIn(b"Pancakes", response.data)

    def test_filter_by_favorites_shows_only_favorited_recipes(self):
        response = self.client.get("/?favorites=1")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Garlic Pasta", response.data)
        self.assertNotIn(b"Pancakes", response.data)
        self.assertNotIn(b"Roast Chicken", response.data)

    def test_combined_tag_and_favorites_filters(self):
        response = self.client.get("/?tag=Dinner&favorites=1")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Garlic Pasta", response.data)
        self.assertNotIn(b"Roast Chicken", response.data)
        self.assertNotIn(b"Pancakes", response.data)

    def test_no_matching_recipes_shows_filter_empty_state(self):
        response = self.client.get("/?tag=Breakfast&favorites=1")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"No matching recipes.", response.data)


if __name__ == "__main__":
    unittest.main()