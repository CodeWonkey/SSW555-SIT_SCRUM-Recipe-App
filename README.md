# CS555 Recipe Journal

[![Tests](https://github.com/CodeWonkey/SSW555-SIT_SCRUM-Recipe-App/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/CodeWonkey/SSW555-SIT_SCRUM-Recipe-App/actions/workflows/tests.yml)

Recipe Journal is a team-developed web application built over four Agile sprints for CS555. The application allows users to collect, organize, and personalize recipes, manage pantry ingredients, plan weekly meals, generate shopping lists, and simplify the cooking experience.

The application is built using Python, Flask, Jinja templates, JavaScript, and CSS. It includes automated testing and GitHub Actions for continuous integration. The application currently uses in-memory storage rather than a persistent database.

## Team members

- Ayden Malahoff-Kamei
- Vikram Prashant Gajendragadkar
- Daniel Oppenheimer
- Jocelyn Mo
- Jamie Weirick
- Turan Islamli

## Sprint Overview

- **Sprint 1:** User accounts, recipe creation, recipe details, and recipe search.
- **Sprint 2:** Favorites, recipe reviews, meal planning, and usability improvements.
- **Sprint 3:** Pantry management, dietary preferences, ingredient conversions, and code refactoring.
- **Sprint 4:** Final feature development, integration, usability improvements, automated testing, and project delivery.

## Sprint 4 — Final Deliverables

Sprint 4 focused on completing the cooking and meal-planning workflow while maintaining compatibility with previously implemented features.

| Story ID | User Story | Owner |
|---|---|---|
| US-29 | Filter recipes by tag or favorites | Daniel |
| US-32 | Use a cooking timer | Daniel |
| US-33 | Edit a weekly meal plan | Jocelyn |
| US-43 | UI improvements | Jocelyn |
| US-35 | Add personal notes to a recipe | Turan |
| US-39 | Add a recipe to a cook-later list | Turan |
| US-34 | Add a photo to a recipe | Ayden |
| US-40 | Receive ingredient expiration alerts | Ayden |
| US-31 | Remove a recipe from favorites | Vikram |
| US-36 | Suggest recipes based on available pantry items | Vikram |
| US-38 | Auto-generate shopping list from weekly meal plan | Vikram |
| US-37 | Enable hands-free cooking mode | Jamie |
| US-42 | Track leftover meals | Jamie |

## Development and Quality Assurance

Throughout the four sprints, the team followed Agile and Scrum practices, using Trello for backlog management and GitHub for version control, feature branches, pull requests, and peer reviews.

The final application includes 401 passing Python tests, additional JavaScript tests, and automated GitHub Actions checks on Python 3.11 and Python 3.12.

## Get started

Requires Python 3.11 or newer.

```bash
python -m venv .venv
# macOS/Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
flask --app app run --debug
```

Open <http://127.0.0.1:5000>. Run the tests with:

```bash
python -m pytest
```

## Project map

```text
app/                       Flask application
app/models.py              Application data models
app/routes.py              Core application routes
app/services/              Recipe, user, and business logic
app/web/                   Feature-specific web routes
app/templates/             Jinja page templates
app/static/css/            Application styling
app/static/js/             Client-side functionality
tests/                     Automated Python and JavaScript tests
docs/                      Project documentation and story planning
notebooks/                 Data model exploration
```

## Working agreements

- Create a branch for each story. Each member should commit at least one new test case for their assigned story from their own account.
- Keep acceptance criteria visible in the issue or pull request.
- Add or update tests with each behavior change.
- Open a pull request for review; avoid committing directly to the default branch.
- Keep secrets and real user data out of the repository.
- Address all requested changes and obtain reviewer approval before merging pull requests.
- Ensure all required GitHub Actions checks pass before merging into the main branch.

## Sharing a recipe

On a recipe page, select **Share** to preview the saved recipe text. Use
**Copy recipe** to paste it into a message, **Download recipe (.txt)** to send
a file, or **Share with an app** when your browser supports device sharing.
If clipboard access is unavailable, the copy button selects the text for manual
copying. Download and manual copying also work without JavaScript.

Sharing includes the title, original servings and ingredient amounts, steps,
and source URL when present. Personal notes, ratings, and reviews are excluded.
Recipients can read the text without an account or a running app. Local app
URLs are not shared because they would point to the recipient's own computer.
The share preview and download keep the app's existing login requirement.

Run the sharing interface checks with `node --test tests/test_recipe_share_ui.cjs`;
the web checks are included in `python -m pytest`.

## Current limits

Recipe detail pages show calories (kcal), protein, carbs, and fat (grams) per serving.
Enter these optional values on the add/edit recipe form using a nutrition source;
enter all four or leave all four blank. Missing or incomplete data displays
"Nutrition info unavailable". Zero is a valid value. Clear all four fields to remove
nutrition data. The backend also accepts an optional `Nutrition` object on `Recipe`.
No additional dependencies or API keys are needed. Nutrition is reported data,
not automatically calculated from ingredients, and uses the existing in-memory
storage (data is lost on restart).

The application currently uses in-memory services rather than a persistent
database. Recipe and user data remain available while the application is
running but are lost when the server restarts.

Future improvements could include persistent database storage, enhanced
browser compatibility, and further usability improvements.
