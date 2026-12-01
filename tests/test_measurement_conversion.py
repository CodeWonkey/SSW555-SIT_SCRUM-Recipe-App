import unittest

from app.services.ingredient_parser import parse_ingredient
from app.services.measurement_conversion import (
    CONVERSION_TARGETS,
    convert_measurements,
    convert_to_metric,
)
from app.services.recipes import Ingredient, Recipe, RecipeService


class MeasurementConversionTests(unittest.TestCase):

    def test_cups_to_milliliters(self):
        ingredients = [Ingredient("Milk", 2, "cups")]

        result = convert_to_metric(ingredients)

        self.assertEqual(result[0].quantity, 473.18)
        self.assertEqual(result[0].unit, "mL")

    def test_ounces_to_grams(self):
        ingredients = [Ingredient("Cheese", 4, "oz")]

        result = convert_to_metric(ingredients)

        self.assertEqual(result[0].quantity, 113.4)
        self.assertEqual(result[0].unit, "g")

    def test_fluid_ounces_to_milliliters(self):
        ingredients = [Ingredient("Water", 2, "fl oz")]

        result = convert_to_metric(ingredients)

        self.assertEqual(result[0].quantity, 59.15)
        self.assertEqual(result[0].unit, "mL")

    def test_unsupported_units_remain_unchanged(self):
        ingredients = [Ingredient("Garlic", 3, "cloves")]

        result = convert_to_metric(ingredients)

        self.assertEqual(result[0], ingredients[0])

    def test_original_ingredients_not_modified(self):
        ingredients = [Ingredient("Milk", 2, "cups")]

        convert_to_metric(ingredients)

        self.assertEqual(ingredients[0].quantity, 2)
        self.assertEqual(ingredients[0].unit, "cups")

    def test_case_insensitive_conversion(self):
        ingredients = [Ingredient("Milk", 1, "CUPS")]

        result = convert_to_metric(ingredients)

        self.assertEqual(result[0].quantity, 236.59)
        self.assertEqual(result[0].unit, "mL")

    def test_serving_scaling_and_conversion(self):
        recipe = Recipe(
            id="test-20",
            title="Milk Recipe",
            ingredients=[Ingredient("Milk", 1, "cup")],
            steps=["Mix"],
            servings=2,
        )

        service = RecipeService([recipe])

        scaled = service.scale_ingredients("test-20", 4)
        converted = convert_to_metric(scaled)

        self.assertEqual(converted[0].quantity, 473.18)
        self.assertEqual(converted[0].unit, "mL")

        # The original saved recipe must remain unchanged.
        self.assertEqual(service.get("test-20").ingredients[0].quantity, 1)
        self.assertEqual(service.get("test-20").ingredients[0].unit, "cup")

    def test_multiple_ingredients(self):
        ingredients = [
            Ingredient("Milk", 2, "cups"),
            Ingredient("Cheese", 4, "oz"),
            Ingredient("Garlic", 3, "cloves"),
        ]

        result = convert_to_metric(ingredients)

        self.assertEqual(len(result), 3)
        self.assertEqual(result[0].unit, "mL")
        self.assertEqual(result[1].unit, "g")
        self.assertEqual(result[2].unit, "cloves")

    def test_common_kitchen_conversions_in_both_directions(self):
        for quantity, source, target, expected in (
            (1, "TbsP.", "mL", 14.79),
            (1, "teaspoon", "mL", 4.93),
            (1, "lb", "g", 453.59),
            (1, "quart", "L", 0.95),
            (1, "L", "pt", 2.11),
            (1, "L", "UK pt", 1.76),
            (1, "kg", "lb", 2.20),
            (1, "gallon", "L", 3.79),
            (1, "imperial gallon", "L", 4.55),
            (1, "fl. oz.", "mL", 29.57),
            (1, "UK fl oz", "mL", 28.41),
            (1, "metric cup", "mL", 250),
            (1, "AU tbsp", "mL", 20),
        ):
            with self.subTest(source=source, target=target):
                result, = convert_measurements([Ingredient("Test", quantity, source)], target_unit=target)
                self.assertEqual((result.quantity, result.unit), (expected, target))

    def test_all_listed_units_convert_within_their_dimension(self):
        for units in CONVERSION_TARGETS.values():
            for source in units:
                for target in units:
                    with self.subTest(source=source, target=target):
                        result, = convert_measurements([Ingredient("Test", 1, source)], target_unit=target)
                        self.assertEqual(result.unit, target)
                        self.assertGreater(result.quantity, 0)

    def test_density_conversions_depend_on_ingredient_and_work_in_reverse(self):
        ingredients = [
            Ingredient("All-Purpose Flour", 1, "cup"),
            Ingredient("Granulated sugar", 1, "cup"),
            Ingredient("Unknown ingredient", 1, "cup"),
        ]
        flour, sugar, unknown = convert_measurements(ingredients, target_unit="g")
        self.assertEqual((flour.quantity, flour.unit), (120, "g"))
        self.assertEqual((sugar.quantity, sugar.unit), (198, "g"))
        self.assertEqual(unknown, ingredients[2])
        self.assertEqual(convert_measurements([flour, sugar], target_unit="cup"), ingredients[:2])

    def test_import_recognizes_multiword_units(self):
        self.assertEqual(
            parse_ingredient("2 UK fl oz whole milk"),
            {"name": "whole milk", "quantity": 2, "unit": "UK fl oz"},
        )


class MeasurementRouteTests(unittest.TestCase):

    def setUp(self):
        from app import create_app
        from app.services.users import UserService

        self.recipe = Recipe(
            id="metric-test",
            title="Metric Test Recipe",
            ingredients=[
                Ingredient("Milk", 2, "cups"),
                Ingredient("Cheese", 4, "oz"),
                Ingredient("Garlic", 3, "cloves"),
            ],
            steps=["Mix ingredients"],
            servings=2,
        )

        self.service = RecipeService([self.recipe])
        self.app = create_app(self.service, UserService())
        self.app.config["TESTING"] = True
        self.client = self.app.test_client()

        self.client.post(
            "/register",
            data={
                "name": "Metric Tester",
                "email": "metric@example.com",
                "password": "Password123!",
                "password_confirm": "Password123!",
            },
        )

    def test_metric_conversion_on_recipe_page(self):
        response = self.client.get("/recipes/metric-test?units=metric")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("473.18 mL Milk", html)
        self.assertIn("113.4 g Cheese", html)
        self.assertIn("3 cloves Garlic", html)

    def test_original_measurements_remain_available(self):
        response = self.client.get("/recipes/metric-test?units=original")
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("2 cups Milk", html)
        self.assertIn("4 oz Cheese", html)

    def test_can_choose_uk_imperial_or_specific_density_based_unit(self):
        self.recipe.ingredients.append(Ingredient("Olive oil", 100, "mL"))
        imperial = self.client.get("/recipes/metric-test?units=imperial")
        self.assertIn("3.52 UK fl oz Olive oil", imperial.get_data(as_text=True))

        weighted = self.client.get("/recipes/metric-test?target_unit=g")
        html = weighted.get_data(as_text=True)
        self.assertEqual(weighted.status_code, 200)
        self.assertIn("91.8 g Olive oil", html)
        self.assertIn("3 cloves Garlic", html)
        self.assertIn('<option value="g" selected>', html)
        self.assertIn("target_unit=g", html)

    def test_scaling_and_conversion_together(self):
        response = self.client.get(
            "/recipes/metric-test?servings=4&units=metric"
        )
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("946.35 mL Milk", html)
        self.assertIn("226.8 g Cheese", html)
        self.assertIn("6 cloves Garlic", html)

    def test_invalid_servings_resets_metric_selection(self):
        response = self.client.get(
            "/recipes/metric-test?servings=abc&units=metric"
        )
        html = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 400)
        self.assertIn(
            "Servings must be a whole number of at least 1",
            html,
        )

        self.assertIn("2 cups Milk", html)
        self.assertIn("4 oz Cheese", html)
        self.assertNotIn("473.18 mL Milk", html)

        self.assertRegex(
            html,
            r'<option value="original"\s+selected',
        )
        self.assertNotRegex(
            html,
            r'<option value="metric"\s+selected',
        )

if __name__ == "__main__":
    unittest.main()
