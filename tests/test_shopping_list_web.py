import unittest

from app import create_app
from app.services.recipes import Ingredient, Recipe, RecipeService
from app.services.users import User, UserService

from tests.tests_helpers import sign_in

class ShoppingListWebTests(unittest.TestCase):
    def setUp(self):
        self.service = RecipeService([
            Recipe(
                "pasta",
                "Tomato Pasta",
                [
                    Ingredient("Tomatoes", 2, "cups"),
                    Ingredient("Olive oil", 1, "tbsp"),
                ],
                ["Cook pasta"],
            ),
            Recipe(
                "soup",
                "Tomato Soup",
                [
                    Ingredient("tomatoes", 1, "cups"),
                    Ingredient("Water", 500, "ml"),
                ],
                ["Simmer"],
            ),
        ])
        self.users = UserService([
            User("test-user", "Test User", "test@example.com", "unused-hash"),
        ])
        self.app = create_app(self.service, self.users)
        self.client = self.app.test_client()
        sign_in(self.client)

    def test_empty_shopping_list(self):
        response = self.client.get("/shopping-list")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your shopping list is empty.", response.data)
        self.assertIn(b"Prepare my list", response.data)
        self.assertIn(b"/shopping-list/prepare", response.data)

    def test_recipe_details_has_add_to_shopping_list_button(self):
        response = self.client.get("/recipes/pasta")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Add to Shopping List", response.data)
        self.assertIn(b"/recipes/pasta/shopping-list", response.data)

    def test_adding_recipe_adds_all_ingredients(self):
        response = self.client.post(
            "/recipes/pasta/shopping-list",
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Tomatoes", response.data)
        self.assertIn(b"Olive oil", response.data)
        self.assertIn(b"2 cups", response.data)
        self.assertIn(b"1 tbsp", response.data)

    def test_added_ingredients_are_unchecked(self):
        self.client.post("/recipes/pasta/shopping-list")
        response = self.client.get("/shopping-list")

        self.assertEqual(response.data.count(b'type="checkbox"'), 2)
        self.assertNotIn(b'checked="checked"', response.data)
        self.assertNotIn(b'type="checkbox" checked', response.data)

    def test_adding_same_recipe_twice_does_not_duplicate_ingredients(self):
        self.client.post("/recipes/pasta/shopping-list")
        self.client.post("/recipes/pasta/shopping-list")

        response = self.client.get("/shopping-list")

        self.assertEqual(response.data.count(b"Tomatoes"), 1)
        self.assertEqual(response.data.count(b"Olive oil"), 1)
        self.assertIn(b"2 cups Tomatoes", response.data)

    def test_matching_ingredients_from_different_recipes_are_combined(self):
        self.client.post("/recipes/pasta/shopping-list")
        self.client.post("/recipes/soup/shopping-list")

        response = self.client.get("/shopping-list")

        self.assertEqual(response.data.count(b"Tomatoes"), 1)
        self.assertIn(b"3 cups Tomatoes", response.data)
        self.assertIn(b"500 ml Water", response.data)

    def test_different_units_remain_separate(self):
        self.service.create(
            Recipe(
                "salad",
                "Tomato Salad",
                [Ingredient("Tomatoes", 200, "grams")],
                ["Mix"],
            )
        )

        self.client.post("/recipes/pasta/shopping-list")
        self.client.post("/recipes/salad/shopping-list")

        response = self.client.get("/shopping-list")

        self.assertIn(b"2 cups Tomatoes", response.data)
        self.assertIn(b"200 grams Tomatoes", response.data)

    def test_adding_nonexistent_recipe_returns_404(self):
        response = self.client.post("/recipes/missing/shopping-list")

        self.assertEqual(response.status_code, 404)

    def test_shopping_list_persists_across_navigation(self):
        self.client.post("/recipes/pasta/shopping-list")
        self.client.get("/")

        response = self.client.get("/shopping-list")

        self.assertIn(b"Tomatoes", response.data)
        self.assertIn(b"Olive oil", response.data)

    def test_deleted_recipe_is_handled(self):
        self.client.post("/recipes/pasta/shopping-list")
        self.service.delete("pasta")

        response = self.client.get("/shopping-list")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Your shopping list is empty.", response.data)

    def test_checking_an_item_adds_it_to_the_pantry_once(self):
        self.client.post("/recipes/pasta/shopping-list")

        response = self.client.post(
            "/shopping-list/items/0/check",
            data={"checked": "1"},
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"checked", response.data)
        pantry = self.users.get("test-user").pantry
        self.assertEqual(len(pantry), 1)
        self.assertEqual((pantry[0].name, pantry[0].quantity, pantry[0].unit), ("Tomatoes", 2, "cups"))

        self.client.post("/shopping-list/items/0/check", data={"checked": "1"})
        self.assertEqual(self.users.get("test-user").pantry[0].quantity, 2)

    def test_manual_pantry_entries_merge_matching_items(self):
        self.client.post(
            "/pantry", data={"name": "Olive oil", "quantity": "1", "unit": "tbsp"}
        )
        response = self.client.post(
            "/pantry",
            data={"name": "olive OIL", "quantity": "2", "unit": "TBSP"},
            follow_redirects=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"3.0 tbsp Olive oil", response.data)
        pantry = self.users.get("test-user").pantry
        self.assertEqual(len(pantry), 1)
        self.assertEqual(pantry[0].quantity, 3)

    def test_prepare_list_combines_meal_plan_and_subtracts_pantry(self):
        user = self.users.get("test-user")
        user.meal_plan["monday"] = ["pasta"]
        user.meal_plan["tuesday"] = ["soup"]
        self.users.add_pantry_item(user.id, "Tomatoes", 3, "cups")
        self.users.add_pantry_item(user.id, "Olive oil", 0.5, "tbsp")

        response = self.client.post("/shopping-list/prepare", follow_redirects=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Prepared your shopping list from the weekly meal plan", response.data)
        self.assertIn(b"0.5 tbsp Olive oil", response.data)
        self.assertIn(b"500 ml Water", response.data)
        self.assertNotIn(b"Tomatoes", response.data)

    def test_prepare_list_sums_recipes_scheduled_multiple_times_and_is_idempotent(self):
        user = self.users.get("test-user")
        user.meal_plan["monday"] = ["pasta"]
        user.meal_plan["tuesday"] = ["pasta"]
        self.users.add_pantry_item(user.id, "Tomatoes", 3, "cups")
        self.users.add_pantry_item(user.id, "Olive oil", 0.5, "tbsp")

        self.client.post("/shopping-list/prepare")
        response = self.client.post("/shopping-list/prepare", follow_redirects=True)

        self.assertIn(b"1 cups Tomatoes", response.data)
        self.assertIn(b"1.5 tbsp Olive oil", response.data)
        self.assertEqual(response.data.count(b"1 cups Tomatoes"), 1)
        self.assertEqual(response.data.count(b"1.5 tbsp Olive oil"), 1)

    def test_prepared_meal_plan_items_are_added_to_manually_selected_recipes(self):
        user = self.users.get("test-user")
        user.meal_plan["monday"] = ["pasta"]
        self.users.add_pantry_item(user.id, "Tomatoes", 2, "cups")
        self.users.add_pantry_item(user.id, "Olive oil", 1, "tbsp")
        self.client.post("/recipes/soup/shopping-list")

        response = self.client.post("/shopping-list/prepare", follow_redirects=True)

        self.assertIn(b"1 cups tomatoes", response.data)
        self.assertIn(b"500 ml Water", response.data)
        self.assertNotIn(b"Olive oil", response.data)

    def test_prepare_list_requires_sign_in(self):
        anonymous = create_app(self.service, self.users).test_client()
        response = anonymous.post("/shopping-list/prepare")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])


if __name__ == "__main__":
    unittest.main()
