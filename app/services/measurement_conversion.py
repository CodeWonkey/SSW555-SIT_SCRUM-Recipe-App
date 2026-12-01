"""Convert cooking measurements using Pint and ingredient reference densities."""
from dataclasses import dataclass
from math import isfinite
import re

from pint import UnitRegistry

from app.models import Ingredient


_UNITS = UnitRegistry()
_UNITS.define("metric_recipe_cup = 250 * milliliter")
_UNITS.define("metric_recipe_tablespoon = 15 * milliliter")
_UNITS.define("metric_recipe_teaspoon = 5 * milliliter")
_UNITS.define("australian_tablespoon = 20 * milliliter")


@dataclass(frozen=True)
class _CookingUnit:
    label: str
    pint_name: str
    system: str
    aliases: str = ""


_MASS = (
    _CookingUnit("µg", "microgram", "metric", "ug|mcg|μg|microgram|micrograms"),
    _CookingUnit("mg", "milligram", "metric", "milligram|milligrams"),
    _CookingUnit("g", "gram", "metric", "gram|grams"),
    _CookingUnit("kg", "kilogram", "metric", "kgs|kilogram|kilograms"),
    _CookingUnit("oz", "ounce", "avoirdupois", "ounce|ounces"),
    _CookingUnit("lb", "pound", "avoirdupois", "lbs|pound|pounds"),
    _CookingUnit("st", "stone", "avoirdupois", "stone|stones"),
)
_VOLUME = (
    _CookingUnit("µL", "microliter", "metric", "ul|μl|microliter|microliters|microlitre|microlitres"),
    _CookingUnit("mL", "milliliter", "metric", "milliliter|milliliters|millilitre|millilitres|cc|cm³|cm^3"),
    _CookingUnit("cL", "centiliter", "metric", "centiliter|centiliters|centilitre|centilitres"),
    _CookingUnit("dL", "deciliter", "metric", "deciliter|deciliters|decilitre|decilitres"),
    _CookingUnit("L", "liter", "metric", "liter|liters|litre|litres"),
    _CookingUnit("metric tsp", "metric_recipe_teaspoon", "metric", "metric teaspoon|metric teaspoons|au tsp|australian teaspoon"),
    _CookingUnit("metric tbsp", "metric_recipe_tablespoon", "metric", "metric tablespoon|metric tablespoons"),
    _CookingUnit("metric cup", "metric_recipe_cup", "metric", "metric cups|au cup|au cups|australian cup|australian cups"),
    _CookingUnit("AU tbsp", "australian_tablespoon", "au", "australian tablespoon|australian tablespoons"),
    _CookingUnit("tsp", "teaspoon", "us", "tsps|teaspoon|teaspoons|us tsp|us teaspoon|us teaspoons"),
    _CookingUnit("tbsp", "tablespoon", "us", "tbs|tbsps|tablespoon|tablespoons|us tbsp|us tablespoon|us tablespoons"),
    _CookingUnit("fl oz", "fluid_ounce", "us", "floz|fluid oz|fluid ounce|fluid ounces|us fl oz|us fluid ounce|us fluid ounces"),
    _CookingUnit("US gill", "gill", "us", "gill|gills|us gills"),
    _CookingUnit("cup", "cup", "us", "cups|us cup|us cups"),
    _CookingUnit("pt", "pint", "us", "pint|pints|us pt|us pint|us pints"),
    _CookingUnit("qt", "quart", "us", "quart|quarts|us qt|us quart|us quarts"),
    _CookingUnit("gal", "gallon", "us", "gallon|gallons|us gal|us gallon|us gallons"),
    _CookingUnit("US dry pt", "dry_pint", "us", "dry pt|dry pint|dry pints|us dry pint|us dry pints"),
    _CookingUnit("US dry qt", "dry_quart", "us", "dry qt|dry quart|dry quarts|us dry quart|us dry quarts"),
    _CookingUnit("US dry gal", "dry_gallon", "us", "dry gal|dry gallon|dry gallons|us dry gallon|us dry gallons"),
    _CookingUnit("UK fl oz", "imperial_fluid_ounce", "imperial", "uk fluid ounce|uk fluid ounces|imperial fl oz|imperial fluid ounce|imperial fluid ounces"),
    _CookingUnit("UK gill", "imperial_gill", "imperial", "uk gills|imperial gill|imperial gills"),
    _CookingUnit("UK cup", "imperial_cup", "imperial", "uk cups|imperial cup|imperial cups"),
    _CookingUnit("UK pt", "imperial_pint", "imperial", "uk pint|uk pints|imperial pint|imperial pints|imperial pt"),
    _CookingUnit("UK qt", "imperial_quart", "imperial", "uk quart|uk quarts|imperial quart|imperial quarts|imperial qt"),
    _CookingUnit("UK gal", "imperial_gallon", "imperial", "uk gallon|uk gallons|imperial gallon|imperial gallons|imperial gal"),
)

CONVERSION_TARGETS = {
    "Volume": tuple(unit.label for unit in _VOLUME),
    "Weight": tuple(unit.label for unit in _MASS),
}
_UNIT_LOOKUP = {
    alias.casefold(): unit
    for unit in (*_MASS, *_VOLUME)
    for alias in (unit.label, *unit.aliases.split("|"))
    if alias
}
_AUTOMATIC_TARGETS = {
    "metric": {"volume": "mL", "mass": "g"},
    "us": {"volume": "cup", "mass": "oz"},
    "imperial": {"volume": "UK fl oz", "mass": "oz"},
}
MEASUREMENT_SYSTEMS = {
    "original": "Original",
    "metric": "Metric",
    "us": "US customary",
    "imperial": "UK imperial",
}

# Put longer names first so imports recognize "fl oz" and "UK pint" in full.
_UNIT_PREFIX = re.compile(
    r"(?:"
    + "|".join(
        r"\s+".join(re.escape(word) + r"\.?" for word in alias.split())
        for alias in sorted(_UNIT_LOOKUP, key=len, reverse=True)
    )
    + r")(?=\s|$)",
    re.IGNORECASE,
)


def match_cooking_unit(text: str) -> re.Match[str] | None:
    """Find a recognized measurement at the start of an ingredient line."""
    return _UNIT_PREFIX.match(text)


# Reference g per stated US measure. Packing and preparation affect bulk density.
# https://www.kingarthurbaking.com/learn/ingredient-weight-chart
_REFERENCE_WEIGHTS = (
    (120, 1, "cup", ("all purpose flour", "flour", "plain flour")),
    (120, 1, "cup", ("bread flour",)),
    (113, 1, "cup", ("whole wheat flour",)),
    (96, 1, "cup", ("almond flour",)),
    (128, 1, "cup", ("coconut flour",)),
    (198, 1, "cup", ("granulated sugar", "white sugar", "sugar")),
    (213, 1, "cup", ("packed brown sugar", "brown sugar packed")),
    (113, 1, "cup", ("powdered sugar", "confectioners sugar", "icing sugar")),
    (113, 0.5, "cup", ("butter", "unsalted butter", "salted butter")),
    (135, 0.5, "cup", ("peanut butter",)),
    (113, 0.5, "cup", ("coconut oil",)),
    (42, 0.5, "cup", ("cocoa powder", "unsweetened cocoa powder")),
    (28, 0.25, "cup", ("cornstarch", "corn starch")),
    (89, 1, "cup", ("rolled oats", "old fashioned oats", "quick cooking oats")),
    (99, 0.5, "cup", ("dry long grain rice", "uncooked long grain rice")),
    (21, 1, "tbsp", ("honey",)),
    (156, 0.5, "cup", ("maple syrup",)),
    (312, 1, "cup", ("corn syrup",)),
    (85, 0.25, "cup", ("molasses",)),
    (18, 1, "tbsp", ("table salt",)),
    (4, 1, "tsp", ("baking powder",)),
    (3, 0.5, "tsp", ("baking soda", "bicarbonate of soda")),
    (6, 2, "tsp", ("instant yeast",)),
    (14, 1, "tbsp", ("vanilla extract",)),
    (227, 1, "cup", ("sour cream",)),
)
_DENSITY_G_PER_ML = {
    name: grams / _UNITS.Quantity(volume, _UNIT_LOOKUP[measure].pint_name).to("milliliter").magnitude
    for grams, volume, measure, names in _REFERENCE_WEIGHTS
    for name in names
}
# FAO/INFOODS Density Database v2.0, liquid water (20 °C), cow's milk, and oils.
# https://www.fao.org/fileadmin/templates/food_composition/documents/density_DB_v2_0_01.pdf
_DENSITY_G_PER_ML.update({
    "water": 0.998,
    "milk": 1.03,
    "whole milk": 1.03,
    "olive oil": 0.918,
    "corn oil": 0.922,
    "peanut oil": 0.914,
    "soybean oil": 0.927,
})


def _find_unit(label: str) -> _CookingUnit | None:
    return _UNIT_LOOKUP.get(" ".join(label.casefold().replace(".", "").split()))


def _convert(ingredient: Ingredient, source: _CookingUnit, target: _CookingUnit) -> Ingredient:
    if source == target:
        return ingredient

    quantity = _UNITS.Quantity(ingredient.quantity, source.pint_name)
    source_is_mass = source in _MASS
    if source_is_mass != (target in _MASS):
        cleaned_name = ingredient.name.casefold().replace("-", " ").replace("'", "").replace("’", "")
        name = " ".join(cleaned_name.split())
        density = _DENSITY_G_PER_ML.get(name)
        if density is None:
            return ingredient
        density_quantity = _UNITS.Quantity(density, "gram / milliliter")
        quantity = quantity / density_quantity if source_is_mass else quantity * density_quantity

    amount = quantity.to(target.pint_name).magnitude
    if not isfinite(amount):
        raise ValueError("Converted ingredient amounts must be finite")
    # Keep familiar two-decimal results without rounding tiny measures to zero.
    rounded = round(amount, 2) if abs(amount) >= 0.01 else float(f"{amount:.3g}")
    return Ingredient(ingredient.name, rounded, target.label)


def convert_measurements(
    ingredients: list[Ingredient], system: str = "original", target_unit: str = ""
) -> list[Ingredient]:
    """Convert to a specific unit, or keep each dimension and choose system defaults."""
    explicit_target = _find_unit(target_unit)
    defaults = _AUTOMATIC_TARGETS.get(system)
    converted = []
    for ingredient in ingredients:
        source = _find_unit(ingredient.unit)
        if source is None:
            converted.append(ingredient)
            continue
        target = explicit_target
        already_in_system = source.system == system or (
            source.system == "avoirdupois" and system in {"us", "imperial"}
        )
        if target is None and defaults and not already_in_system:
            dimension = "mass" if source in _MASS else "volume"
            target = _UNIT_LOOKUP[defaults[dimension].casefold()]
        converted.append(_convert(ingredient, source, target) if target else ingredient)
    return converted


def convert_to_metric(ingredients: list[Ingredient]) -> list[Ingredient]:
    """Convert supported measurements to metric without modifying the recipe."""
    return convert_measurements(ingredients, system="metric")
