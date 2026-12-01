from __future__ import annotations

import re
import uuid
from datetime import date, datetime, timezone
from dataclasses import dataclass, field
from typing import Iterable

from werkzeug.security import check_password_hash, generate_password_hash

from app.services.meal_plan import add_recipe, empty_plan, remove_recipe
from app.services.pantry import PantryItem, add_item

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MIN_PASSWORD_LENGTH = 8

# Value is what we store. Label is what the profile shows.
DIETARY_RESTRICTIONS = (
    ("vegetarian", "Vegetarian"),
    ("gluten-free", "Gluten-free"),
    ("dairy-free", "Dairy-free"),
    ("vegan", "Vegan"),
)
# Milk and wheat are covered by the dairy-free and gluten-free choices above.
ALLERGIES = (
    ("peanuts", "Peanuts"),
    ("tree-nuts", "Tree nuts"),
    ("shellfish", "Shellfish"),
    ("eggs", "Eggs"),
    ("soy", "Soy"),
    ("sesame", "Sesame"),
)
_ALLOWED_RESTRICTIONS = {value for value, _label in DIETARY_RESTRICTIONS}
_ALLOWED_ALLERGIES = {value for value, _label in ALLERGIES}
_ALLERGY_LABELS = {label.casefold(): value for value, label in ALLERGIES}
_MAX_ALLERGY_LENGTH = 40

@dataclass(frozen=True)
class CookingEvent:
    """A single occasion when a user cooked a recipe."""

    recipe_id: str
    cooked_at: datetime


@dataclass(frozen=True)
class Leftover:
    """Leftover portions saved for one recipe on a particular day."""

    recipe_id: str
    portions: int
    stored_on: date


@dataclass
class User:
    id: str
    name: str
    email: str
    password_hash: str
    dietary_restrictions: set[str] = field(default_factory=set)
    allergies: set[str] = field(default_factory=set)
    other_allergies: set[str] = field(default_factory=set)
    meal_plan: dict[str, list[str]] = field(default_factory=empty_plan)
    favorites: list[str] = field(default_factory=list)
    cook_later: list[str] = field(default_factory=list)
    cooking_history: list[CookingEvent] = field(default_factory=list)
    leftovers: list[Leftover] = field(default_factory=list)
    pantry: list[PantryItem] = field(default_factory=list)
    personal_notes: dict[str, str] = field(default_factory=dict)



class UserService:
    """In-memory accounts. Passwords are stored only as hashes."""

    def __init__(self, users: Iterable[User] = ()) -> None:
        self._by_email: dict[str, User] = {}
        self._by_id: dict[str, User] = {}
        for user in users:
            self._store(user)

    def register(self, *, name: str, email: str, password: str) -> User:
        clean_name = name.strip()
        clean_email = email.strip()
        if not clean_name:
            raise ValueError("Name is required")
        if not _EMAIL.fullmatch(clean_email):
            raise ValueError("Enter a valid email address")
        if not password:
            raise ValueError("Password is required")
        if len(password) < MIN_PASSWORD_LENGTH:
            raise ValueError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters")
        if self.get_by_email(clean_email) is not None:
            raise ValueError("An account with this email already exists")

        user = User(
            id=uuid.uuid4().hex[:8],
            name=clean_name,
            email=clean_email,
            password_hash=generate_password_hash(password),
        )
        self._store(user)
        return user

    def get(self, user_id: str) -> User | None:
        return self._by_id.get(user_id)

    def get_by_email(self, email: str) -> User | None:
        return self._by_email.get(email.strip().casefold())

    def authenticate(self, email: str, password: str) -> User | None:
        user = self.get_by_email(email)
        if user is not None and self.password_matches(user, password):
            return user
        return None

    def password_matches(self, user: User, password: str) -> bool:
        return check_password_hash(user.password_hash, password)

    def update_dietary_restrictions(self, user_id: str, restrictions: Iterable[str]) -> User:
        """Replace this account's dietary restrictions with the given choices.

        An empty selection clears them. Unknown choices are rejected and the
        previously saved set is left unchanged. Allergies are not changed.
        """
        user = self._require_user(user_id)

        user.dietary_restrictions = self._clean_choices(
            restrictions, _ALLOWED_RESTRICTIONS, "dietary restriction"
        )
        return user

    def update_profile_preferences(
        self,
        user_id: str,
        restrictions: Iterable[str],
        allergies: Iterable[str],
        other_allergies: str = "",
    ) -> User:
        """Replace dietary restrictions and allergies together.

        Validation runs before anything is saved, so an invalid choice leaves
        the account unchanged. A typed allergy that matches a checkbox is stored
        as that checkbox instead of a second custom entry.
        """
        user = self._require_user(user_id)

        cleaned_restrictions = self._clean_choices(
            restrictions, _ALLOWED_RESTRICTIONS, "dietary restriction"
        )
        cleaned_allergies = self._clean_choices(allergies, _ALLOWED_ALLERGIES, "allergy")
        cleaned_allergies, cleaned_other = self._clean_other_allergies(
            other_allergies, cleaned_allergies
        )
        user.dietary_restrictions = cleaned_restrictions
        user.allergies = cleaned_allergies
        user.other_allergies = cleaned_other
        return user

    def _clean_choices(self, selected: Iterable[str], allowed: set[str], kind: str) -> set[str]:
        cleaned: set[str] = set()
        for raw in selected:
            key = raw.strip().casefold()
            if not key:
                continue
            if key not in allowed:
                raise ValueError(f"Unsupported {kind}: {raw.strip()}")
            cleaned.add(key)
        return cleaned

    def _clean_other_allergies(self, raw: str, selected: set[str]) -> tuple[set[str], set[str]]:
        extras: dict[str, str] = {}
        for piece in raw.split(","):
            text = " ".join(piece.split())
            if not text:
                continue
            if len(text) > _MAX_ALLERGY_LENGTH:
                raise ValueError(f"Each allergy must be {_MAX_ALLERGY_LENGTH} characters or fewer")
            key = text.casefold()
            if key in _ALLOWED_ALLERGIES:
                selected.add(key)
                continue
            if key in _ALLERGY_LABELS:
                selected.add(_ALLERGY_LABELS[key])
                continue
            extras.setdefault(key, text)
        return selected, set(extras.values())

    def assign_meal(self, user_id: str, day: str, recipe_id: str) -> User:
        """Assign a saved recipe to one day of this account's weekly plan."""
        user = self._require_user(user_id)
        user.meal_plan = add_recipe(user.meal_plan, day, recipe_id)
        return user

    def remove_meal(self, user_id: str, day: str, recipe_id: str) -> User:
        """Remove a recipe from one day. Saved recipes and other days stay as they are."""
        user = self._require_user(user_id)
        user.meal_plan = remove_recipe(user.meal_plan, day, recipe_id)
        return user
    
    def save_favorite(self, user_id: str, recipe_id: str) -> User:
        user = self._require_user(user_id)
        if recipe_id not in user.favorites:
            user.favorites.append(recipe_id)
        return user

    def remove_favorite(self, user_id: str, recipe_id: str) -> User:
        """Remove a saved recipe for one user, if it is present."""
        user = self._require_user(user_id)
        if recipe_id in user.favorites:
            user.favorites.remove(recipe_id)
        return user

    def save_cook_later(self, user_id: str, recipe_id: str) -> User:
        """Add a recipe to this user's personal cook-later list."""
        user = self._require_user(user_id)

        if recipe_id not in user.cook_later:
            user.cook_later.append(recipe_id)

        return user

    def remove_cook_later(self, user_id: str, recipe_id: str) -> User:
        """Remove a recipe from this user's personal cook-later list."""
        user = self._require_user(user_id)

        if recipe_id in user.cook_later:
            user.cook_later.remove(recipe_id)

        return user

    def save_personal_note(
        self,
        user_id: str,
        recipe_id: str,
        note: str,
    ) -> User:
        """Save or update a personal note for a user's saved recipe."""
        user = self._require_user(user_id)

        if recipe_id not in user.favorites:
            raise ValueError("Recipe must be saved before adding a personal note")

        cleaned_note = note.strip()

        if len(cleaned_note) > 2000:
            raise ValueError("Personal note must be 2000 characters or fewer")

        if cleaned_note:
            user.personal_notes[recipe_id] = cleaned_note
        else:
            user.personal_notes.pop(recipe_id, None)

        return user

    def mark_recipe_cooked(
        self,
        user_id: str,
        recipe_id: str,
        cooked_at: datetime | None = None,
    ) -> CookingEvent:
        """Record one cooking event for a user."""
        user = self._require_user(user_id)

        if not recipe_id.strip():
            raise ValueError("Recipe ID is required")

        timestamp = cooked_at if cooked_at is not None else datetime.now(timezone.utc)

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("Cooking timestamp must include a timezone")

        event = CookingEvent(
            recipe_id=recipe_id,
            cooked_at=timestamp,
        )

        user.cooking_history.append(event)
        return event

    def get_cooking_history(self, user_id: str) -> list[CookingEvent]:
        """Return cooking events in reverse chronological order."""
        user = self._require_user(user_id)

        return sorted(
            user.cooking_history,
            key=lambda event: event.cooked_at,
            reverse=True,
        )

    def save_leftovers(self, user_id: str, recipe_id: str,
                       portions: int, stored_on: date) -> Leftover:
        """Save leftovers only to the signed-in user's account."""
        user = self._require_user(user_id)
        if not recipe_id or not recipe_id.strip():
            raise ValueError("Recipe ID is required")
        if type(portions) is not int or portions < 1:
            raise ValueError("Portions must be a whole number greater than zero")
        if type(stored_on) is not date:
            raise ValueError("Enter a valid storage date")
        entry = Leftover(recipe_id, portions, stored_on)
        user.leftovers.append(entry)
        return entry

    def get_leftovers(self, user_id: str) -> list[Leftover]:
        """Newest storage dates first, without changing saved entry order."""
        return sorted(self._require_user(user_id).leftovers,
                      key=lambda entry: entry.stored_on, reverse=True)

    def add_pantry_item(
        self,
        user_id: str,
        name: str,
        quantity: float | str,
        unit: str,
        expiration_date: date | str | None = None,
    ) -> PantryItem:
        """Add a pantry item, combining entries with the same name, unit, and expiration."""
        user = self._require_user(user_id)
        return add_item(user.pantry, name, quantity, unit, expiration_date)

    def _require_user(self, user_id: str) -> User:
        user = self.get(user_id)
        if user is None:
            raise ValueError("Account not found")
        return user

    def _store(self, user: User) -> None:
        self._by_email[user.email.casefold()] = user
        self._by_id[user.id] = user
