"""Pantry validation and quantity aggregation, independent of accounts."""
from dataclasses import dataclass
from datetime import date
from math import isfinite


@dataclass
class PantryItem:
    """An ingredient a user has available, with its quantity and optional expiration."""

    name: str
    quantity: float
    unit: str
    expiration_date: date | None = None

    def expiration_status(self, today: date) -> str | None:
        if self.expiration_date is None:
            return None
        days_remaining = (self.expiration_date - today).days
        if days_remaining < 0:
            return "expired"
        if days_remaining <= 3:
            return "expiring-soon"
        return None


def add_item(
    items: list[PantryItem],
    name: str,
    quantity: float | str,
    unit: str,
    expiration_date: date | str | None = None,
) -> PantryItem:
    clean_name = " ".join(name.split())
    clean_unit = " ".join(unit.split())
    if not clean_name:
        raise ValueError("Ingredient name is required")
    if not clean_unit:
        raise ValueError("Unit is required")
    try:
        clean_quantity = float(quantity)
    except (TypeError, ValueError):
        raise ValueError("Quantity must be a number") from None
    if not isfinite(clean_quantity) or clean_quantity <= 0:
        raise ValueError("Quantity must be a finite number greater than zero")

    if isinstance(expiration_date, str):
        raw_date = expiration_date.strip()
        try:
            expiration_date = date.fromisoformat(raw_date) if raw_date else None
        except ValueError:
            raise ValueError("Enter a valid expiration date") from None
    if expiration_date is not None and type(expiration_date) is not date:
        raise ValueError("Enter a valid expiration date")

    item_key = (clean_name.casefold(), clean_unit.casefold(), expiration_date)
    for item in items:
        if (item.name.casefold(), item.unit.casefold(), item.expiration_date) == item_key:
            item.quantity += clean_quantity
            return item

    item = PantryItem(clean_name, clean_quantity, clean_unit, expiration_date)
    items.append(item)
    return item
