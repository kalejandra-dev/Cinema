# Cinema
Web application for a movie theater with multiple screens. Users can browse movies that are currently showing or will be shown in the next few days, view details of each movie, and book tickets for a specific screening. They can also include popcorn and drinks in their booking. Managing staff add movies and showtimes, and edit the food and beverage items available for sale in the theater.

- Contributors: Alejandra, Haoqi and Martin.

## Features

- **Billboard** (`/`): released movies with at least one showtime in the next 14 days.
- **What's On** (`/whats-on`): today's screenings that have not started yet.
- **Coming soon** (`/coming-soon`): movies whose release date is in the future. Their
  showtimes can already be booked (pre-sale).
- **Movie detail**: poster, synopsis, director, cast, YouTube trailer and up to 3 stills.
  Showtimes are grouped in day tabs (loaded with `fetch`, no page reload) and show the
  seats left.
- **Snacks menu** (`/snacks`): public page with all food, combos and deals, grouped by
  category (drinks, popcorn, nachos, hot dogs, sweets).
- **Booking**:
  1. **Seats**: seat map. Seats booked by other people turn grey every few seconds without
     reloading the page.
  2. **Food & drinks**: snacks menu with `− n +` quantity controls, or "No food, just tickets".
  3. **Confirm**: the total is shown before confirming, and a **confirmation email** is sent.
- **Prices**:
  - Tickets depend on the day: Monday and Wednesday ("día del espectador") 5 €;
    Tuesday, Thursday, Friday 7 €; Saturday, Sunday 11 €.
  - **Combos** (0 tickets): food only, sold together at one price.
  - **Deals** (1 or more tickets): the package price is its food; its tickets are added
    at the ticket price of the showtime's day. A deal can't include more tickets than the
    seats chosen.
  - Bookings keep the prices paid, so later price changes don't affect them.
- **My bookings**: upcoming bookings first (with poster), then past ones. Each one shows
  seats, packages, food and total.
- **Staff pages**:
  - Movies: add, edit and delete (poster, stills, trailer, director, cast, release date).
  - Showtimes: list by day and screen (with pages), add with a movie search, delete.
    New showtimes must be in the future and can't overlap another one in the same screen.
  - Food & drinks: add, edit (category, size/detail, image), mark as sold out and delete.
  - Packages: add, edit, hide and delete.
- **Access control**: only customers can book and see their bookings; only staff can use
  the "Manage" pages. Sign up needs a valid email and a password of at least 8 characters.
- Following the labs: app factory + blueprints, Flask-SQLAlchemy, **Flask-Login** for sessions,
  **CSRF protection** with Flask-WTF, images (posters, stills, food) stored in the database
  and served by a route.

## Project structure

The project follows the same layout as the lab application (microblog):
an application factory (`create_app`) plus one blueprint per area.

```
Cinema/                      <- project folder (repository)
├── .env                     # SECRET_KEY, database, email settings (NOT committed)
├── .gitignore
├── requirements.txt
├── README.md
├── instance/                # local SQLite database, created by Flask (NOT committed)
└── cinema/                  <- Python package with the app
    ├── __init__.py          # create_app(), db, LoginManager, CSRFProtect
    ├── model.py             # SQLAlchemy models (Movie, MovieStill, Screen, Showtime, User,
    │                        #   Booking, FoodItem, Package, TicketPrice...)
    ├── main.py              # blueprint "main": billboard, what's on, coming soon, movie detail,
    │                        #   snacks, booking, my bookings, images
    ├── auth.py              # blueprint "auth": register, login, logout + customer_required / admin_required
    ├── admin.py             # blueprint "admin": manage movies, showtimes, food, packages
    ├── mail.py              # booking confirmation email
    ├── commands.py          # flask init-db / create-admin / reset-db / seed-demo
    ├── static/
    │   ├── style.css
    │   ├── logo.svg, bg_page.jpeg
    │   ├── hero/            # images of the home page carousel
    │   ├── posters/, snacks/  # images used by seed-demo
    │   ├── hero-carousel.js # home page carousel
    │   ├── reveal.js        # cards fade in when they scroll into view
    │   ├── showtimes.js     # movie detail: day tabs (fetch)
    │   ├── movie_detail.js  # movie detail: stills carousel and trailer
    │   ├── seat_map.js      # booking step 1: seats, price, taken seats refreshed with fetch
    │   ├── booking_food.js  # booking step 2: live totals
    │   └── snack_menu.js    # booking step 2: "− n +" controls of the snacks menu
    └── templates/
        ├── base.html        # common layout, every page extends it
        ├── _poster.html     # partial: movie poster or placeholder
        ├── _booking_card.html  # partial: one booking in "My bookings"
        ├── _snack_menu.html # partial: the snacks menu (public page and booking)
        ├── main/            # index, whats_on, coming_soon, movie_detail, snacks, booking,
        │                    #   booking_food, booking_snacks, my_bookings
        ├── auth/            # login, register
        └── admin/           # manage_movies, edit_movie, _movie_fields, manage_showtimes,
                             #   manage_food, edit_food, manage_packages, edit_package,
                             #   _package_fields
```

## Setup (once per computer)

1. Create and activate a virtual environment, then install the dependencies:

   macOS / Linux:
   ```
   python3 -m venv .venv
   . .venv/bin/activate
   pip install -r requirements.txt
   ```

   Windows:
   ```
   py -3 -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   ```

   Activate the virtual environment again every time you open a new terminal.

2. Create a `.env` file in the project folder (next to `requirements.txt`).

   Local development (SQLite):
   ```
   SECRET_KEY=put-something-long-and-random-here
   SQLALCHEMY_DATABASE_URI=sqlite:///cinema.db
   ```

   Lab MariaDB (only works from the lab computers or https://aulavirtual.lab.it.uc3m.es/):
   ```
   SECRET_KEY=put-something-long-and-random-here
   SQLALCHEMY_DATABASE_URI=mysql+pymysql://27_webapp_XX:PASSWORD@mysql.lab.it.uc3m.es/27_webapp_XXa
   ```
   If the password contains `@`, `:`, `/` or `#`, write them as `%40`, `%3A`, `%2F`, `%23`.

   Optional, to send a confirmation email after each booking (for Gmail, create an
   "App password" in your Google account and use its 16 letters, without spaces, as
   `MAIL_PASSWORD`):
   ```
   MAIL_SERVER=smtp.gmail.com
   MAIL_PORT=587
   MAIL_USERNAME=your.address@gmail.com
   MAIL_PASSWORD=your-app-password
   ```
   Without `MAIL_SERVER` the email is printed in the terminal where Flask runs.

   Each person creates their own `.env`. It is in `.gitignore`, never commit it.

3. Create the tables, the 6 screens and the ticket prices:
   ```
   flask --app=cinema init-db
   ```

4. Create a staff user (it asks for an email and a password):
   ```
   flask --app=cinema create-admin
   ```
   Customers sign up from the web (`/register`). Users created there are always customers.

5. Optional, local only: add demo movies with showtimes, the snacks menu and a demo
   customer (`user@cinema.com` / `user`):
   ```
   flask --app=cinema seed-demo
   ```

## Running the app

```
flask --debug --app=cinema run
```

Open http://127.0.0.1:5000 in the browser and log in with the staff user to add
movies, showtimes, food and packages from the "Manage" pages. Stop the server with Ctrl + C.

If `flask` gives `No module named 'dotenv'` (or another missing module) although the
virtual environment is active, use `python -m flask ...` instead of `flask ...`.

## Database commands

| Command                            | What it does                                                        |
|------------------------------------|---------------------------------------------------------------------|
| `flask --app=cinema init-db`       | Creates missing tables, the 6 screens and the ticket prices. Safe to run again. |
| `flask --app=cinema create-admin`  | Creates a staff user (asks for email and password)                  |
| `flask --app=cinema reset-db`      | DELETES all data and recreates the tables, screens and prices (empty cinema) |
| `flask --app=cinema seed-demo`     | Adds demo movies with showtimes, the snacks menu and a demo customer. Skips what already exists. |
| `flask --app=cinema seed-demo --menu-only` | Only the snacks menu (food, combos, deals). Use this one on the lab MariaDB. |

### When `model.py` changes

`init-db` creates new **tables**, but it does not add new **columns** to tables that
already exist. After a `git pull` that adds columns:

- **Your local SQLite**: you can run `reset-db` (it deletes your local data), then
  `create-admin` and `seed-demo` again.
- **The lab MariaDB (shared by the whole group)**: **never run `reset-db`**. Add the new
  columns with `ALTER TABLE ... ADD COLUMN ...` (one person, once) and then run `init-db`.
  Tell the group when it's done so nobody runs it twice.

Whoever changes `model.py` should write in the pull request the `ALTER TABLE` needed.

## Routes

Use these endpoint names with `url_for` in templates and redirects.

| Endpoint                  | URL                                       | Method | Access     |
|---------------------------|-------------------------------------------|--------|------------|
| `main.index`              | `/`                                       | GET    | public     |
| `main.whats_on`           | `/whats-on`                               | GET    | public     |
| `main.coming_soon`        | `/coming-soon`                            | GET    | public     |
| `main.snacks`             | `/snacks`                                 | GET    | public     |
| `main.movie_detail`       | `/movie/<movie_id>`                       | GET    | public     |
| `main.movie_showtimes`    | `/movie/<movie_id>/showtimes?date=YYYY-MM-DD` (JSON) | GET | public |
| `main.movie_poster`       | `/movie/<movie_id>/poster`                | GET    | public     |
| `main.movie_still`        | `/movie/<movie_id>/still/<position>`      | GET    | public     |
| `main.food_image`         | `/food/<food_id>/image`                   | GET    | public     |
| `main.package_image`      | `/package/<package_id>/image`             | GET    | public     |
| `main.booking`            | `/booking/<showtime_id>` (step 1: seats)  | GET    | customers  |
| `main.taken_seats_json`   | `/booking/<showtime_id>/taken` (JSON)     | GET    | customers  |
| `main.booking_food`       | `/booking/<showtime_id>/food?seats=C5&seats=C6` (step 2) | GET | customers |
| `main.booking_snacks`     | `/booking/<showtime_id>/snacks`           | GET, POST | customers |
| `main.confirm_booking`    | `/booking/<showtime_id>/confirm`          | POST   | customers  |
| `main.my_bookings`        | `/my_bookings`                            | GET    | customers  |
| `auth.register`           | `/register`                               | GET    | public     |
| `auth.register_post`      | `/register`                               | POST   | public     |
| `auth.login`              | `/login`                                  | GET    | public     |
| `auth.login_post`         | `/login`                                  | POST   | public     |
| `auth.logout`             | `/logout`                                 | GET    | logged in  |
| `admin.manage_movies`     | `/admin/movies`                           | GET    | staff only |
| `admin.new_movie`         | `/admin/movies/new`                       | POST   | staff only |
| `admin.search_movies`     | `/admin/movies/search?q=...` (JSON)       | GET    | staff only |
| `admin.edit_movie`        | `/admin/movies/<movie_id>/edit`           | GET    | staff only |
| `admin.edit_movie_post`   | `/admin/movies/<movie_id>/edit`           | POST   | staff only |
| `admin.delete_movie`      | `/admin/movies/<movie_id>/delete`         | POST   | staff only |
| `admin.manage_showtimes`  | `/admin/showtimes`                        | GET    | staff only |
| `admin.new_showtime`      | `/admin/showtimes/new`                    | POST   | staff only |
| `admin.delete_showtime`   | `/admin/showtimes/<showtime_id>/delete`   | POST   | staff only |
| `admin.manage_food`       | `/admin/food`                             | GET    | staff only |
| `admin.new_food`          | `/admin/food/new`                         | POST   | staff only |
| `admin.edit_food`         | `/admin/food/<food_id>/edit`              | GET    | staff only |
| `admin.edit_food_post`    | `/admin/food/<food_id>/edit`              | POST   | staff only |
| `admin.toggle_food`       | `/admin/food/<food_id>/toggle`            | POST   | staff only |
| `admin.delete_food`       | `/admin/food/<food_id>/delete`            | POST   | staff only |
| `admin.manage_packages`   | `/admin/packages`                         | GET    | staff only |
| `admin.new_package`       | `/admin/packages/new`                     | POST   | staff only |
| `admin.edit_package`      | `/admin/packages/<package_id>/edit`       | GET    | staff only |
| `admin.edit_package_post` | `/admin/packages/<package_id>/edit`       | POST   | staff only |
| `admin.toggle_package`    | `/admin/packages/<package_id>/toggle`     | POST   | staff only |
| `admin.delete_package`    | `/admin/packages/<package_id>/delete`     | POST   | staff only |

Every `method="post"` form must include the CSRF token, or the server answers 400:
```html
<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
```

## Team rules

1. Nobody commits directly to `main`. To enforce it: Settings → Branches → Add branch
   protection rule on `main`, and enable "Require a pull request before merging" (with 1
   approval). This also blocks `git push --force` to `main`.
2. Run `git pull` before you start working every day.
3. One branch per task, and keep them short: 1–2 days is better than 2 weeks.
4. Do not commit `.env`, `.venv/`, `instance/`, passwords or database dumps.
5. Tell the others which files or tables you are going to change, so you don't overwrite each other's work.

## Useful commands

Bring the latest changes from `main` into your branch:
```
git status            # you must be on your branch
git fetch origin
git merge origin/main
```

<img width="406" height="218" alt="Screenshot 2026-10-19 at 16 10 11" src="https://github.com/user-attachments/assets/59b20b1c-6848-49f4-8749-9a97d743c5d2" />