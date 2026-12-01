import uuid

from flask import Blueprint, Response, abort, render_template, request, redirect, url_for, flash, send_file, session
from werkzeug.utils import secure_filename
from app.services.diet_labels import clean_diet_labels, diet_label_choices, is_unsuitable
from app.services.measurement_conversion import (
    CONVERSION_TARGETS,
    MEASUREMENT_SYSTEMS,
    convert_measurements,
)
from app.services.recipe_fetch import fetch_recipe_html
from app.services.recipe_import import build_recipe_draft, extract_recipe
from app.services.recipe_pdf import recipe_pdf
from app.services.recipe_share import recipe_share_text
from app.services.recipes import RecipeNotFound, ReviewNotFound, ReviewPermissionDenied, RecipeService, Recipe
from app.services.users import UserService
from app.web.accounts import register_account_routes
from app.web.forms import parse_recipe_form, parse_recipe_photo
from app.web.inventory import register_inventory_routes
from app.web.planning import register_planning_routes


def create_blueprint(service: RecipeService, users: UserService) -> Blueprint:
    bp = Blueprint("main", __name__)

    def current_user():
        user_id = session.get("user_id")
        if not user_id:
            return None
        return users.get(user_id)
    
    def _get_recipe_or_404(recipe_id: str) -> Recipe:
        try:
            return service.get(recipe_id)
        except RecipeNotFound:
            abort(404)
            raise

    register_account_routes(bp, users, current_user)
    register_inventory_routes(bp, service, users, current_user)
    register_planning_routes(bp, service, users, current_user)

    PUBLIC_ENDPOINTS = {"main.login", "main.register"}

    @bp.before_request
    def require_login():
        if request.endpoint in PUBLIC_ENDPOINTS or "user_id" in session:
            return None
        return redirect(url_for("main.login", next=request.full_path.rstrip("?")))

    @bp.get("/")
    def home():
        query = request.args.get("q", "").strip()
        sort = request.args.get("sort", "newest")
        selected_tag = request.args.get("tag", "").strip()
        favorites_only = request.args.get("favorites") == "1"

        if sort not in {"newest", "az", "za"}:
            sort = "newest"

        viewer = current_user()
        favorite_ids = viewer.favorites if viewer else set()

        all_recipes = service.list_recipes()
        available_tags = sorted(
            {tag.strip() for recipe in all_recipes for tag in recipe.tags if tag.strip()},
            key=str.casefold,
        )

        recipes = service.search(query)

        if selected_tag:
            needle = selected_tag.casefold()
            recipes = [
                r for r in recipes
                if any(t.casefold() == needle for t in r.tags)
            ]

        if favorites_only:
            recipes = [
                r for r in recipes
                if r.id in favorite_ids or r.favorite
            ]

        if sort == "newest":
            recipes = list(reversed(recipes))
        else:
            recipes = sorted(
                recipes,
                key=lambda recipe: recipe.title.casefold(),
                reverse=(sort == "za")
            )

        return render_template(
            "index.html",
            recipes=recipes,
            query=query,
            sort=sort,
            selected_tag=selected_tag,
            favorites_only=favorites_only,
            available_tags=available_tags,
            unsuitable_ids={
                recipe.id for recipe in recipes if is_unsuitable(recipe, viewer)
            },
        )
    
    def _requested_servings(default: int) -> int:
        if "servings" not in request.args:
            return default
        try:
            return int(request.args["servings"])
        except ValueError:
            raise ValueError("Servings must be a whole number of at least 1") from None

    def _scaled_view(recipe: Recipe):
        system = request.args.get("units", "original")
        if system not in MEASUREMENT_SYSTEMS:
            system = "original"
        target_unit = request.args.get("target_unit", "")
        if not any(target_unit in units for units in CONVERSION_TARGETS.values()):
            target_unit = ""
        try:
            target = _requested_servings(recipe.servings)
            ingredients = service.scale_ingredients(recipe.id, target)
            if system != "original" or target_unit:
                ingredients = convert_measurements(ingredients, system, target_unit)
        except ValueError as exc:
            return recipe.servings, recipe.ingredients, "original", "", str(exc)
        return target, ingredients, system, target_unit, None

    @bp.get("/recipes/<recipe_id>/cook")
    def cook_recipe(recipe_id: str):
        recipe = _get_recipe_or_404(recipe_id)
        return render_template("cook_recipe.html", recipe=recipe)

    @bp.get("/recipes/<recipe_id>")
    def recipe_detail(recipe_id: str):
        recipe = _get_recipe_or_404(recipe_id)

        user = current_user()
        
        target_servings, ingredients, measurement_system, target_unit, error = _scaled_view(recipe)

        return render_template(
            "recipe_detail.html",
            recipe=recipe,
            is_saved=user is not None and recipe_id in user.favorites,
            is_cook_later=user is not None and recipe_id in user.cook_later,
            ingredients=ingredients,
            target_servings=target_servings,
            servings_error=error,
            measurement_system=measurement_system,
            measurement_systems=MEASUREMENT_SYSTEMS,
            target_unit=target_unit,
            conversion_targets=CONVERSION_TARGETS,
            unsuitable=is_unsuitable(recipe, user),
            personal_note=user.personal_notes.get(recipe_id, "") if user else "",
        ), 400 if error else 200

    @bp.get("/recipes/<recipe_id>/photo")
    def recipe_photo(recipe_id: str):
        photo = _get_recipe_or_404(recipe_id).photo
        if photo is None:
            abort(404)
        return Response(
            photo.data,
            mimetype=photo.mimetype,
            headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
        )

    @bp.post("/recipes/<recipe_id>/personal-note")
    def save_personal_note(recipe_id: str):
        _get_recipe_or_404(recipe_id)

        user = current_user()
        if user is None:
            return redirect(url_for("main.login"))

        try:
            users.save_personal_note(
                user.id,
                recipe_id,
                request.form.get("personal_note", ""),
            )
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("main.recipe_detail", recipe_id=recipe_id))

        flash("Personal note saved.", "success")
        return redirect(url_for("main.recipe_detail", recipe_id=recipe_id))

    @bp.get("/recipes/<recipe_id>/export.pdf")
    def export_recipe_pdf(recipe_id: str):
        recipe = _get_recipe_or_404(recipe_id)
        filename = secure_filename(recipe.title)[:100] or "recipe"
        return send_file(recipe_pdf(recipe), mimetype="application/pdf",
                         as_attachment=True, download_name=f"{filename}.pdf")

    @bp.get("/recipes/<recipe_id>/share")
    def share_recipe(recipe_id: str):
        recipe = _get_recipe_or_404(recipe_id)
        return render_template(
            "share_recipe.html", recipe=recipe, share_text=recipe_share_text(recipe)
        )

    @bp.get("/recipes/<recipe_id>/share.txt")
    def download_shared_recipe(recipe_id: str):
        recipe = _get_recipe_or_404(recipe_id)
        return Response(
            recipe_share_text(recipe),
            mimetype="text/plain",
            headers={"Content-Disposition": 'attachment; filename="recipe.txt"'},
        )

    def _label_choices(existing=()):
        return diet_label_choices(current_user(), existing)

    def _recipe_form_values(*, include_nutrition: bool = True, existing_labels=()) -> dict:
        values = parse_recipe_form(request.form, include_nutrition=include_nutrition)
        values["diet_labels"] = clean_diet_labels(
            request.form.getlist("diet_labels"),
            current_user(),
            existing_labels,
        )
        return values

    @bp.route("/recipes/add", methods=["GET", "POST"])
    def add_recipe():
        if request.method == "POST":
            form_values = _recipe_form_values(include_nutrition=False)
            imported = request.form.get("_imported") == "1"
            try:
                form_values = _recipe_form_values()
            except ValueError as e:
                flash(str(e), "danger")
                return render_template(
                    "add_recipe.html",
                    draft=form_values,
                    imported=imported,
                    diet_label_choices=_label_choices(),
                )

            try:
                photo = parse_recipe_photo(request.files.get("photo"))
                new_recipe = Recipe(id=str(uuid.uuid4())[:8], photo=photo, **form_values)
                service.create(new_recipe)
                return redirect(url_for("main.home"))
            except ValueError as e:
                return render_template(
                    "add_recipe.html",
                    draft=form_values,
                    imported=imported,
                    form_error=str(e),
                    diet_label_choices=_label_choices(),
                ), 400

        return render_template(
            "add_recipe.html",
            diet_label_choices=_label_choices(),
        )

    @bp.route("/recipes/<recipe_id>/edit", methods=["GET", "POST"])
    def edit_recipe(recipe_id: str):
        recipe = _get_recipe_or_404(recipe_id)
        draft = None

        if request.method == "POST":
            try:
                draft = _recipe_form_values(existing_labels=recipe.diet_labels)
                photo = parse_recipe_photo(request.files.get("photo"))
                if photo is not None:
                    draft["photo"] = photo
                service.update(recipe_id, **draft)
                return redirect(url_for("main.recipe_detail", recipe_id=recipe_id))
            except ValueError as e:
                flash(str(e), "danger")

        return render_template(
            "add_recipe.html",
            recipe=recipe,
            draft=draft,
            diet_label_choices=_label_choices(recipe.diet_labels),
        )

    @bp.post("/recipes/<recipe_id>/reviews")
    def submit_recipe_review(recipe_id: str):
        _get_recipe_or_404(recipe_id)
        rating = _form_int("rating")
        
        try:
            service.add_review(
                recipe_id=recipe_id,
                author_id=session["user_id"],
                author_name=session.get("user_name", "User"),
                rating=rating,
                text=request.form.get("review", ""),
            )
            flash("Review submitted successfully.", "success")

        except ValueError as error:
            flash(str(error), "danger")

        return redirect(
            url_for("main.recipe_detail", recipe_id=recipe_id)
        )

    @bp.route("/recipes/<recipe_id>/reviews/<review_id>/edit", methods=["GET", "POST"])
    def edit_submitted_review(recipe_id: str, review_id: str):
        recipe = _get_recipe_or_404(recipe_id)
        try:
            review = service.get_review(recipe_id, review_id)
        except ReviewNotFound:
            abort(404)
        if review.author_id != session["user_id"]:
            abort(403)

        if request.method == "POST":
            try:
                service.edit_review(
                    recipe_id, review_id, session["user_id"],
                    _form_int("rating"), request.form.get("review", ""),
                )
            except ReviewNotFound:
                abort(404)
            except ReviewPermissionDenied:
                abort(403)
            except ValueError as error:
                flash(str(error), "danger")
            else:
                flash("Review updated successfully.", "success")
                return redirect(url_for("main.recipe_detail", recipe_id=recipe_id))

        return render_template(
            "edit_review.html",
            recipe=recipe,
            review=review,
            form_rating=request.form.get("rating", str(review.rating)),
            form_text=request.form.get("review", review.text),
        )

    @bp.post("/recipes/<recipe_id>/reviews/<review_id>/delete")
    def delete_submitted_review(recipe_id: str, review_id: str):
        _get_recipe_or_404(recipe_id)
        try:
            service.delete_review(recipe_id, review_id, session["user_id"])
        except ReviewNotFound:
            abort(404)
        except ReviewPermissionDenied:
            abort(403)
        flash("Review deleted successfully.", "success")
        return redirect(url_for("main.recipe_detail", recipe_id=recipe_id))

    def _form_int(field: str) -> int:
        try:
            return int(request.form.get(field, ""))
        except ValueError:
            return 0

    @bp.post("/recipes/<recipe_id>/rate")
    def rate_recipe(recipe_id: str):
        _get_recipe_or_404(recipe_id)
        stars = _form_int("stars")

        try:
            service.rate(recipe_id, stars)
            flash(f"Rated recipe {stars}/5 stars.", "success")
        except ValueError as error:
            flash(str(error), "danger")

        return redirect(url_for("main.recipe_detail", recipe_id=recipe_id))

    @bp.post("/recipes/<recipe_id>/delete")
    def delete_recipe(recipe_id: str):
        recipe = _get_recipe_or_404(recipe_id)

        service.delete(recipe_id)
        flash(f'Deleted "{recipe.title}".', "success")
        return redirect(url_for("main.home"))

    @bp.route("/recipes/import", methods=["GET", "POST"])
    def import_recipe():
        source_url = ""
        error = None

        if request.method == "POST":
            source_url = request.form.get("source_url", "").strip()
            try:
                html = fetch_recipe_html(source_url)
                draft = build_recipe_draft(extract_recipe(html), source_url)
                return render_template(
                    "add_recipe.html",
                    draft=draft,
                    imported=True,
                    diet_label_choices=_label_choices(),
                )
            except ValueError as exc:
                error = str(exc)

        return render_template(
            "import_recipe.html", source_url=source_url, error=error
        ), 400 if error else 200

    return bp
