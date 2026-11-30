"""US-33: Edit a weekly meal plan.

Acceptance criteria covered:
- removing a recipe from a day takes it off that day
- the recipe stays in saved recipes
- the same recipe stays on any other day
- a day with nothing left shows "Nothing planned."
"""

import unittest

from app import create_app
from app.services.meal_plan import add_recipe, empty_plan, remove_recipe
from app.services.recipes import Ingredient, Recipe, RecipeService
from app.services.users import UserService


def sample_service():
    return RecipeService([
        Recipe("pasta", "Tomato Pasta", [Ingredient("Tomato", 2)], ["Boil"]),
        Recipe("soup", "Vegetable Soup", [Ingredient("Carrot", 1)], ["Simmer"]),
    ])


class RemoveMealServiceTests(unittest.TestCase):
    def test_remove_recipe_clears_only_the_selected_day(self):
        plan = add_recipe(empty_plan(), "monday", "pasta")
        plan = add_recipe(plan, "monday", "soup")
        plan = add_recipe(plan, "friday", "pasta")

        updated = remove_recipe(plan, "Monday", "pasta")

        self.assertEqual(updated["monday"], ["soup"])
        self.assertEqual(updated["friday"], ["pasta"])

    def test_removing_the_last_recipe_leaves_the_day_empty(self):
        plan = add_recipe(empty_plan(), "tuesday", "pasta")

        updated = remove_recipe(plan, "tuesday", "pasta")

        self.assertEqual(updated["tuesday"], [])

    def test_unknown_day_is_rejected_and_the_plan_stays(self):
        plan = add_recipe(empty_plan(), "monday", "pasta")

        with self.assertRaises(ValueError):
            remove_recipe(plan, "yesterday", "pasta")
        self.assertEqual(plan["monday"], ["pasta"])


class EditMealPlanWebTests(unittest.TestCase):
    def setUp(self):
        self.service = sample_service()
        self.users = UserService()
        self.user = self.users.register(
            name="John Doe", email="john@example.com", password="johnnydoe-123"
        )
        self.users.save_favorite(self.user.id, "pasta")
        self.client = create_app(self.service, self.users).test_client()

    def login(self):
        return self.client.post(
            "/login", data={"email": "john@example.com", "password": "johnnydoe-123"}
        )

    def day_section(self, html: str, day: str) -> str:
        start = html.split(f'id="day-{day}"', 1)[1]
        return start.split("</section>", 1)[0]

    def plan(self, day, recipe_id):
        self.client.post("/meal-plan", data={"day": day, "recipe_id": recipe_id})

    def test_remove_requires_an_account(self):
        response = self.client.post(
            "/meal-plan/remove", data={"day": "monday", "recipe_id": "pasta"}
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_remove_from_one_day_keeps_the_recipe_saved_and_on_other_days(self):
        self.login()
        self.plan("monday", "pasta")
        self.plan("monday", "soup")
        self.plan("friday", "pasta")

        response = self.client.post(
            "/meal-plan/remove",
            data={"day": "monday", "recipe_id": "pasta"},
            follow_redirects=True,
        )
        html = response.data.decode()
        monday = self.day_section(html, "monday")
        friday = self.day_section(html, "friday")

        self.assertEqual(response.status_code, 200)
        self.assertNotIn("Tomato Pasta", monday)
        self.assertIn("Vegetable Soup", monday)
        self.assertNotIn("Nothing planned.", monday)
        self.assertIn("Tomato Pasta", friday)
        self.assertIn('value="pasta"', html)
        self.assertEqual(self.users.get(self.user.id).meal_plan["monday"], ["soup"])
        self.assertEqual(self.users.get(self.user.id).meal_plan["friday"], ["pasta"])
        self.assertEqual(self.users.get(self.user.id).favorites, ["pasta"])
        self.assertEqual(self.service.get("pasta").title, "Tomato Pasta")

        saved = self.client.get("/favorites")
        self.assertIn(b"Tomato Pasta", saved.data)

    def test_empty_day_shows_nothing_planned(self):
        self.login()
        self.plan("tuesday", "pasta")

        response = self.client.post(
            "/meal-plan/remove",
            data={"day": "tuesday", "recipe_id": "pasta"},
            follow_redirects=True,
        )
        tuesday = self.day_section(response.data.decode(), "tuesday")

        self.assertIn("Nothing planned.", tuesday)
        self.assertNotIn("Tomato Pasta", tuesday)
        self.assertEqual(self.users.get(self.user.id).meal_plan["tuesday"], [])
        self.assertEqual(self.service.get("pasta").title, "Tomato Pasta")

    def test_each_planned_recipe_has_its_own_remove_control(self):
        self.login()
        self.plan("monday", "pasta")

        monday = self.day_section(self.client.get("/meal-plan").data.decode(), "monday")

        self.assertIn("/meal-plan/remove", monday)
        self.assertIn('value="monday"', monday)
        self.assertIn('value="pasta"', monday)
        self.assertIn("Remove", monday)


if __name__ == "__main__":
    unittest.main()
