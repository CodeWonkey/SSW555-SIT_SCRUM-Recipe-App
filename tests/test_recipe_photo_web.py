from io import BytesIO
import unittest

from PIL import Image

from app import create_app
from app.models import Recipe
from app.services.recipes import RecipeService
from app.web.forms import MAX_RECIPE_PHOTO_BYTES
from tests.test_add_recipe_web import form_data
from tests.tests_helpers import sign_in


def photo_bytes(image_format, color="green"):
    output = BytesIO()
    Image.new("RGB", (12, 8), color).save(output, format=image_format)
    return output.getvalue()


class RecipePhotoWebTests(unittest.TestCase):
    def setUp(self):
        self.service = RecipeService([Recipe("r1", "Pancakes", [], ["Cook"])])
        self.app = create_app(self.service)
        self.client = sign_in(self.app.test_client())

    def test_add_and_edit_forms_accept_photo_uploads(self):
        for url in ("/recipes/add", "/recipes/r1/edit"):
            with self.subTest(url=url):
                page = self.client.get(url)
                self.assertIn(b'enctype="multipart/form-data"', page.data)
                self.assertIn(b'type="file" id="photo" name="photo"', page.data)

    def test_create_displays_supported_photos_with_the_correct_recipe(self):
        for image_format, mimetype in (("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")):
            with self.subTest(image_format=image_format):
                data = photo_bytes(image_format)
                response = self.client.post("/recipes/add", data=form_data(
                    photo=(BytesIO(data), "upload.bin", "application/octet-stream"),
                ))

                self.assertEqual(response.status_code, 302)
                recipe = self.service.list_recipes()[-1]
                detail_url = f"/recipes/{recipe.id}"
                photo_url = f"{detail_url}/photo"
                for url in ("/", detail_url):
                    page = self.client.get(url)
                    self.assertIn(f'src="{photo_url}" alt="Photo of Pancakes"'.encode(), page.data)
                photo = self.client.get(photo_url)
                self.assertEqual(photo.status_code, 200)
                self.assertEqual(photo.mimetype, mimetype)
                self.assertEqual(photo.data, data)

        self.assertNotIn(b'class="recipe-photo', self.client.get("/recipes/r1").data)
        self.assertEqual(self.client.get("/recipes/r1/photo").status_code, 404)

    def test_edit_adds_and_replaces_a_photo_and_a_blank_upload_keeps_it(self):
        photo_url = "/recipes/r1/photo"
        for color in ("green", "red"):
            data = photo_bytes("PNG", color)
            response = self.client.post("/recipes/r1/edit", data=form_data(
                photo=(BytesIO(data), "pancakes.png"),
            ), follow_redirects=True)
            self.assertIn(b'src="/recipes/r1/photo"', response.data)
            self.assertEqual(self.client.get(photo_url).data, data)

        edit_page = self.client.get("/recipes/r1/edit")
        self.assertIn(b"Replace recipe photo", edit_page.data)
        self.assertIn(b'src="/recipes/r1/photo"', edit_page.data)
        response = self.client.post("/recipes/r1/edit", data=form_data(
            title="Blueberry pancakes", photo=(BytesIO(), ""),
        ))
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.service.get("r1").title, "Blueberry pancakes")
        self.assertEqual(self.client.get(photo_url).data, photo_bytes("PNG", "red"))

    def test_invalid_images_are_rejected_without_creating_a_recipe(self):
        invalid_images = (
            b"", b"not an image", photo_bytes("GIF"),
            photo_bytes("JPEG")[:-10], photo_bytes("PNG")[:-15], photo_bytes("WEBP")[:-10],
        )
        for invalid in invalid_images:
            with self.subTest(invalid=invalid[:12]):
                response = self.client.post("/recipes/add", data=form_data(
                    title="Unsaved waffles", photo=(BytesIO(invalid), "waffles.jpg", "image/jpeg"),
                ))
                self.assertEqual(response.status_code, 400)
                self.assertIn(b"Choose a valid JPEG, PNG, or WebP recipe photo", response.data)
                self.assertIn(b'value="Unsaved waffles"', response.data)
                self.assertEqual(len(self.service.list_recipes()), 1)

    def test_invalid_replacement_keeps_the_saved_recipe_and_photo(self):
        data = photo_bytes("JPEG")
        self.client.post("/recipes/r1/edit", data=form_data(photo=(BytesIO(data), "pancakes.jpg")))
        response = self.client.post("/recipes/r1/edit", data=form_data(
            title="Unsaved waffles", photo=(BytesIO(b"bad file"), "waffles.png"),
        ))
        self.assertIn(b"Choose a valid JPEG, PNG, or WebP recipe photo", response.data)
        self.assertIn(b'value="Unsaved waffles"', response.data)
        self.assertEqual(self.service.get("r1").title, "Pancakes")
        self.assertEqual(self.client.get("/recipes/r1/photo").data, data)

    def test_oversized_photos_are_rejected(self):
        for size, status in ((MAX_RECIPE_PHOTO_BYTES + 1, 400), (self.app.config["MAX_CONTENT_LENGTH"], 413)):
            with self.subTest(size=size):
                response = self.client.post("/recipes/add", data=form_data(
                    photo=(BytesIO(b"x" * size), "pancakes.png"),
                ))
                self.assertEqual(response.status_code, status)
                self.assertEqual(len(self.service.list_recipes()), 1)

    def test_photo_requires_sign_in_and_is_gone_after_recipe_deletion(self):
        data = photo_bytes("PNG")
        self.client.post("/recipes/r1/edit", data=form_data(photo=(BytesIO(data), "pancakes.png")))
        response = self.app.test_client().get("/recipes/r1/photo")
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.location.startswith("/login"))

        self.client.post("/recipes/r1/delete")
        self.assertEqual(self.client.get("/recipes/r1/photo").status_code, 404)
