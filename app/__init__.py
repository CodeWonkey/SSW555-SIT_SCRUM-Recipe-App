from __future__ import annotations

import os

try:
    from flask import Flask
except ModuleNotFoundError:  # Domain tests can run before web dependencies are installed.
    Flask = None  # type: ignore[assignment,misc]

from app.services.recipes import RecipeService
from app.services.users import UserService


def create_app(service: RecipeService | None = None, users: UserService | None = None):
    if Flask is None:
        raise RuntimeError("Install the project dependencies with `python -m pip install -r requirements.txt`.")
    from app.routes import create_blueprint
    from app.web.forms import MAX_RECIPE_PHOTO_BYTES

    app = Flask(__name__)
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-me")
    # Leave room for the recipe fields and multipart overhead alongside the photo.
    app.config["MAX_CONTENT_LENGTH"] = MAX_RECIPE_PHOTO_BYTES + 1024 * 1024
    app.config["RECIPE_SERVICE"] = service or RecipeService()
    app.config["USER_SERVICE"] = users or UserService()
    app.register_blueprint(create_blueprint(app.config["RECIPE_SERVICE"], app.config["USER_SERVICE"]))
    return app


app = create_app() if Flask is not None else None
