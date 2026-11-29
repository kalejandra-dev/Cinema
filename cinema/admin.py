import datetime
import re
from urllib.parse import urlparse, parse_qs
from decimal import Decimal, InvalidOperation

from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from sqlalchemy import func
from sqlalchemy.orm import selectinload

from . import db
from .model import Movie, MovieStill, Screen, Showtime, Booking, FoodItem, FoodCategory, Package, PackageItem
from .auth import admin_required

bp = Blueprint("admin", __name__)


def read_image(field, max_size):
    """Read an optional uploaded image from request.files (like the profile picture in lab 5).

    Returns (data, mime_type, error): (None, None, None) if no file was chosen,
    or (None, None, "message") if the file is not valid.
    """
    upload = request.files.get(field)
    if not upload or not upload.filename:
        return None, None, None
    data = upload.read()
    if len(data) > max_size:
        return None, None, f"The image is too big (max {max_size // (1024 * 1024)} MiB)."
    if not upload.content_type.startswith("image/"):
        return None, None, "The file must be an image."
    return data, upload.content_type, None


YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


def parse_youtube_trailer(value):
    """Accept only YouTube URLs and save a validated 11-character video ID."""
    value = value.strip()
    if not value:
        return None
    try:
        parsed = urlparse(value)
        host = (parsed.hostname or "").lower()
        if parsed.scheme != "https":
            return False
        if host in ("youtube.com", "www.youtube.com", "m.youtube.com"):
            if parsed.path == "/watch":
                ident = parse_qs(parsed.query).get("v", [""])[0]
            elif parsed.path.startswith(("/embed/", "/shorts/")):
                ident = parsed.path.split("/")[2]
            else:
                return False
        elif host in ("youtu.be", "www.youtu.be"):
            ident = parsed.path.strip("/").split("/")[0]
        else:
            return False
    except (ValueError, IndexError):
        return False
    return ident if YOUTUBE_ID.fullmatch(ident or "") else False


def read_movie_fields(form):
    """Return validated movie metadata, or an error string."""
    title = form.get("title", "").strip()
    genre = form.get("genre", "").strip()
    synopsis = form.get("synopsis", "").strip()
    age_rating = form.get("age_rating", "").strip()
    director = form.get("director", "").strip()
    cast_members = form.get("cast_members", "").strip()
    trailer_id = parse_youtube_trailer(form.get("trailer_url", ""))
    try:
        duration = int(form.get("duration", ""))
        release_date = (datetime.date.fromisoformat(form["release_date"])
                        if form.get("release_date") else None)
    except (TypeError, ValueError):
        return None, "Enter a valid duration and release date."
    if not (title and len(title) <= 200 and 0 < duration <= 600):
        return None, "Enter a movie title and a duration between 1 and 600 minutes."
    if (len(genre) > 100 or len(synopsis) > 2000 or len(age_rating) > 20
            or len(director) > 200 or len(cast_members) > 1000):
        return None, "One of the movie details is too long."
    if trailer_id is False:
        return None, "Use an HTTPS YouTube watch, short, or embed URL for the trailer."
    return {
        "title": title, "genre": genre, "synopsis": synopsis,
        "age_rating": age_rating, "duration": duration,
        "release_date": release_date, "director": director or None,
        "cast_members": cast_members or None,
        "trailer_youtube_id": trailer_id,
    }, None


def read_movie_stills():
    """Validate all three uploaded stills BEFORE modifying any database objects.

    Returns position -> (bytes, MIME) for provided files, or a validation error.
    """
    stills = {}
    for position in range(1, 4):
        upload = request.files.get(f"still_{position}")
        if not upload or not upload.filename:
            continue
        mime = upload.mimetype
        if mime not in ("image/jpeg", "image/png", "image/webp"):
            return None, f"Screenshot {position}: use JPEG, PNG or WebP."
        data = upload.read(MovieStill.MAX_STILL_SIZE + 1)
        if len(data) > MovieStill.MAX_STILL_SIZE:
            return None, f"Screenshot {position}: image exceeds 2 MiB."
        is_jpeg = mime == "image/jpeg" and data.startswith(b"\xff\xd8\xff")
        is_png = mime == "image/png" and data.startswith(b"\x89PNG\r\n\x1a\n")
        is_webp = mime == "image/webp" and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
        if not (is_jpeg or is_png or is_webp):
            return None, f"Screenshot {position}: the file is not a valid {mime} image."
        stills[position] = (data, mime)
    return stills, None


def read_movie_poster():
    """Validate an optional poster with the existing upload size limit."""
    upload = request.files.get("poster")
    if not upload or not upload.filename:
        return None, None
    data, mime, error = read_image("poster", Movie.MAX_POSTER_SIZE)
    if error:
        return None, error
    return (data, mime), None

# The blueprint is registered with url_prefix="/admin" in __init__.py,
# so "/movies" here is /admin/movies in the browser.


# ====== Movies ======

@bp.route("/movies")
@admin_required
def manage_movies():
    q = request.args.get("q", "").strip()[:80]
    movie_query = db.select(Movie)
    if q:
        movie_query = movie_query.where(Movie.title.ilike(f"%{q}%"))
    total_movies = db.session.scalar(
        db.select(func.count()).select_from(movie_query.subquery())
    ) or 0
    per_page = 20
    total_pages = max(1, (total_movies + per_page - 1) // per_page)
    page = max(1, min(request.args.get("page", default=1, type=int) or 1, total_pages))
    movies = db.session.scalars(
        movie_query.order_by(Movie.title, Movie.id)
        .offset((page - 1) * per_page).limit(per_page)
    ).all()
    return render_template(
        "admin/manage_movies.html", movies=movies, q=q, page=page,
        total_pages=total_pages, total_movies=total_movies,
    )


@bp.route("/movies/new", methods=["POST"])
@admin_required
def new_movie():
    data, error = read_movie_fields(request.form)
    if error:
        flash(error)
        return redirect(url_for("admin.manage_movies"))

    stills, error = read_movie_stills()
    if error:
        flash(error)
        return redirect(url_for("admin.manage_movies"))

    poster, error = read_movie_poster()
    if error:
        flash(error)
        return redirect(url_for("admin.manage_movies"))

    movie = Movie(**data)
    if poster is not None:
        movie.poster_data, movie.poster_mime_type = poster
    for position, (image_data, image_mime_type) in stills.items():
        movie.stills.append(MovieStill(
            position=position,
            image_data=image_data,
            image_mime_type=image_mime_type,
        ))

    db.session.add(movie)
    db.session.commit()
    flash(f"Movie '{movie.title}' added.")
    return redirect(url_for("admin.manage_movies"))


@bp.route("/movies/<int:movie_id>/edit")
@admin_required
def edit_movie(movie_id):
    movie = db.get_or_404(Movie, movie_id)
    return render_template("admin/edit_movie.html", movie=movie)


@bp.route("/movies/<int:movie_id>/edit", methods=["POST"])
@admin_required
def edit_movie_post(movie_id):
    movie = db.get_or_404(Movie, movie_id)
    back_url = url_for("admin.edit_movie", movie_id=movie.id)

    data, error = read_movie_fields(request.form)
    if error:
        flash(error)
        return redirect(back_url)
    stills, error = read_movie_stills()
    if error:
        flash(error)
        return redirect(back_url)
    poster, error = read_movie_poster()
    if error:
        flash(error)
        return redirect(back_url)

    for field, value in data.items():
        setattr(movie, field, value)
    if poster is not None:
        movie.poster_data, movie.poster_mime_type = poster

    # Replace or remove each still independently. Upload takes precedence over remove.
    existing = {still.position: still for still in movie.stills}
    for position in range(1, 4):
        old = existing.get(position)
        if position in stills:
            image_data, image_mime_type = stills[position]
            if old:
                old.image_data = image_data
                old.image_mime_type = image_mime_type
            else:
                movie.stills.append(MovieStill(
                    position=position,
                    image_data=image_data,
                    image_mime_type=image_mime_type,
                ))
        elif request.form.get(f"remove_still_{position}") and old:
            movie.stills.remove(old)

    db.session.commit()
    flash(f"Movie '{movie.title}' updated.")
    return redirect(back_url)


@bp.route("/movies/<int:movie_id>/delete", methods=["POST"])
@admin_required
def delete_movie(movie_id):
    movie = db.get_or_404(Movie, movie_id)
    if movie.showtimes:
        flash(f"'{movie.title}' has showtimes. Delete them first.")
        return redirect(url_for("admin.manage_movies"))
    db.session.delete(movie)
    db.session.commit()
    flash(f"Movie '{movie.title}' deleted.")
    return redirect(url_for("admin.manage_movies"))


# ====== Showtimes ======

@bp.route("/showtimes")
@admin_required
def manage_showtimes():
    """Show a single date, optionally one screen, with server-side pagination."""
    today = datetime.date.today()

    try:
        selected_date = datetime.date.fromisoformat(
            request.args.get("date", today.isoformat())
        )
    except (TypeError, ValueError):
        selected_date = today

    screens = db.session.scalars(
        db.select(Screen).order_by(Screen.name)
    ).all()
    screen_id = request.args.get("screen_id", type=int)
    if screen_id not in {screen.id for screen in screens}:
        screen_id = None

    filters = [Showtime.date == selected_date]
    if screen_id is not None:
        filters.append(Showtime.screen_id == screen_id)

    total_showtimes = db.session.scalar(
        db.select(func.count(Showtime.id)).where(*filters)
    ) or 0

    page_size = 30
    total_pages = max(1, (total_showtimes + page_size - 1) // page_size)
    requested_page = request.args.get("page", default=1, type=int) or 1
    page = max(1, min(requested_page, total_pages))

    showtimes = db.session.scalars(
        db.select(Showtime)
        .where(*filters)
        .options(selectinload(Showtime.movie), selectinload(Showtime.screen))
        .order_by(Showtime.time, Showtime.screen_id, Showtime.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    # Count seats booked without loading all Booking objects per screening.
    booked_by_showtime = {}
    if showtimes:
        rows = db.session.execute(
            db.select(Booking.showtime_id, func.sum(Booking.num_seats))
            .where(Booking.showtime_id.in_([s.id for s in showtimes]))
            .group_by(Booking.showtime_id)
        ).all()
        booked_by_showtime = {showtime_id: int(count) for showtime_id, count in rows}

    has_movies = db.session.scalar(db.select(Movie.id).limit(1)) is not None

    return render_template(
        "admin/manage_showtimes.html",
        showtimes=showtimes,
        screens=screens,
        booked_by_showtime=booked_by_showtime,
        total_showtimes=total_showtimes,
        total_pages=total_pages,
        page=page,
        has_movies=has_movies,
        selected_date=selected_date,
        selected_screen_id=screen_id,
        previous_date=selected_date - datetime.timedelta(days=1),
        next_date=selected_date + datetime.timedelta(days=1),
        today=today.isoformat(),
        new_showtime_date=max(today, selected_date).isoformat(),
    )


@bp.route("/movies/search")
@admin_required
def search_movies():
    """Return at most 10 matching movie titles for the Add Showtime selector."""
    term = request.args.get("q", "").strip()[:80]
    if len(term) < 2:
        return jsonify(movies=[])

    movies = db.session.execute(
        db.select(Movie.id, Movie.title, Movie.duration)
        .where(Movie.title.ilike(f"%{term}%"))
        .order_by(Movie.title)
        .limit(10)
    ).all()
    return jsonify(movies=[
        {"id": movie_id, "title": title, "duration": duration}
        for movie_id, title, duration in movies
    ])

def overlapping_showtime(screen, movie, date, time):
    """Return a showtime in the same screen that overlaps with the new one, or None."""
    start = datetime.datetime.combine(date, time)
    end = start + datetime.timedelta(minutes=movie.duration)
    query = db.select(Showtime).where(Showtime.screen_id == screen.id,
                                      Showtime.date == date)
    for other in db.session.scalars(query):
        other_start = datetime.datetime.combine(other.date, other.time)
        other_end = other_start + datetime.timedelta(minutes=other.movie.duration)
        if start < other_end and other_start < end:
            return other
    return None


@bp.route("/showtimes/new", methods=["POST"])
@admin_required
def new_showtime():
    """Create a screening and return to the date/screen being edited."""
    chosen_date = request.form.get("date", "")
    screen_id = request.form.get("screen_id", type=int)
    return_screen_id = request.form.get("return_screen_id", type=int)
    back_url = url_for(
        "admin.manage_showtimes",
        date=chosen_date or datetime.date.today().isoformat(),
        screen_id=return_screen_id,
    )

    movie_id = request.form.get("movie_id", type=int)
    movie = db.session.get(Movie, movie_id) if movie_id else None
    screen = db.session.get(Screen, screen_id) if screen_id else None
    try:
        date = datetime.date.fromisoformat(chosen_date)
        time = datetime.time.fromisoformat(request.form.get("time", ""))
    except (TypeError, ValueError):
        date = time = None

    if not movie or not screen or not date or not time:
        flash("Please choose a movie, a screen, a date and a time.")
        return redirect(back_url)

    if datetime.datetime.combine(date, time) <= datetime.datetime.now():
        flash("The showtime must be in the future.")
        return redirect(back_url)

    other = overlapping_showtime(screen, movie, date, time)
    if other:
        flash(f"{screen.name} is busy then: '{other.movie.title}' "
              f"starts at {other.time.strftime('%H:%M')}.")
        return redirect(back_url)

    db.session.add(Showtime(movie=movie, screen=screen, date=date, time=time))
    db.session.commit()
    flash(f"Showtime added: '{movie.title}' on {date.strftime('%d/%m/%Y')} "
          f"at {time.strftime('%H:%M')}.")
    return redirect(back_url)

@bp.route("/showtimes/<int:showtime_id>/delete", methods=["POST"])
@admin_required
def delete_showtime(showtime_id):
    showtime = db.get_or_404(Showtime, showtime_id)
    screen_filter = request.form.get("return_screen_id", type=int)
    back_url = url_for(
        "admin.manage_showtimes",
        date=showtime.date.isoformat(),
        screen_id=screen_filter,
    )

    if showtime.bookings:
        flash("This showtime already has bookings, it can't be deleted.")
        return redirect(back_url)

    db.session.delete(showtime)
    db.session.commit()
    flash("Showtime deleted.")
    return redirect(back_url)

# ====== Food & drinks ======

@bp.route("/food")
@admin_required
def manage_food():
    food = db.session.scalars(
        db.select(FoodItem).order_by(FoodItem.category, FoodItem.name)
    ).all()
    return render_template("admin/manage_food.html", food=food, categories=FoodCategory)

def read_food_form(form):
    """Read and check the fields of the food forms (new and edit).

    Returns (name, description, category, detail, price), or None if something is not valid.
    """
    name = form.get("name", "").strip()
    try:
        price = Decimal(form.get("price", ""))
        category = FoodCategory[form.get("category", "")]
    except (InvalidOperation, KeyError):
        return None
    if not name or not price.is_finite() or price < 0:
        return None
    return (name, form.get("description", "").strip(), category,
            form.get("detail", "").strip(), price)


@bp.route("/food/new", methods=["POST"])
@admin_required
def new_food():
    data = read_food_form(request.form)
    if data is None:
        flash("A name, a category and a valid price are required.")
        return redirect(url_for("admin.manage_food"))
    image_data, image_mime_type, error = read_image("image", FoodItem.MAX_IMAGE_SIZE)
    if error:
        flash(error)
        return redirect(url_for("admin.manage_food"))
    name, description, category, detail, price = data

    db.session.add(FoodItem(
        name=name,
        description=description,
        category=category,
        detail=detail,
        price=price,
        available="available" in request.form,  # unchecked checkboxes are not sent
        image_data=image_data,
        image_mime_type=image_mime_type,
    ))
    db.session.commit()
    flash(f"'{name}' added.")
    return redirect(url_for("admin.manage_food"))


@bp.route("/food/<int:food_id>/edit")
@admin_required
def edit_food(food_id):
    item = db.get_or_404(FoodItem, food_id)
    return render_template("admin/edit_food.html", item=item, categories=FoodCategory)


@bp.route("/food/<int:food_id>/edit", methods=["POST"])
@admin_required
def edit_food_post(food_id):
    item = db.get_or_404(FoodItem, food_id)
    data = read_food_form(request.form)
    if data is None:
        flash("A name, a category and a valid price are required.")
        return redirect(url_for("admin.edit_food", food_id=item.id))
    image_data, image_mime_type, error = read_image("image", FoodItem.MAX_IMAGE_SIZE)
    if error:
        flash(error)
        return redirect(url_for("admin.edit_food", food_id=item.id))

    # Bookings already made keep the price they paid (BookingItem.price)
    item.name, item.description, item.category, item.detail, item.price = data
    item.available = "available" in request.form
    if image_data:                      # a new image replaces the old one
        item.image_data, item.image_mime_type = image_data, image_mime_type
    db.session.commit()
    flash(f"'{item.name}' updated.")
    return redirect(url_for("admin.manage_food"))


@bp.route("/food/<int:food_id>/toggle", methods=["POST"])
@admin_required
def toggle_food(food_id):
    item = db.get_or_404(FoodItem, food_id)
    item.available = not item.available
    db.session.commit()
    flash(f"'{item.name}' is now {'available' if item.available else 'sold out'}.")
    return redirect(url_for("admin.manage_food"))


@bp.route("/food/<int:food_id>/delete", methods=["POST"])
@admin_required
def delete_food(food_id):
    item = db.get_or_404(FoodItem, food_id)
    if item.booking_items or item.package_items:
        flash(f"'{item.name}' is used in bookings or packages. "
              "Mark it as sold out instead.")
        return redirect(url_for("admin.manage_food"))
    db.session.delete(item)
    db.session.commit()
    flash(f"'{item.name}' deleted.")
    return redirect(url_for("admin.manage_food"))

# ====== Packages (tickets + food, with a discount) ======

MAX_PACKAGE_TICKETS = 10
MAX_PACKAGE_ITEM_QUANTITY = 10


def read_package_form(form, food):
    """Read and check the fields of the package forms (new and edit).

    Returns (name, description, ticket_quantity, price, contents), where
    contents is a list of (FoodItem, quantity), or None if something is not valid.
    """
    name = form.get("name", "").strip()
    try:
        ticket_quantity = int(form.get("ticket_quantity", ""))
        price = Decimal(form.get("price", ""))
    except (ValueError, InvalidOperation):
        return None
    # 0 tickets: a combo (only food). 1 or more: a deal (tickets + food)
    if (not name or not 0 <= ticket_quantity <= MAX_PACKAGE_TICKETS
            or not price.is_finite() or price < 0):
        return None

    contents = []
    for item in food:
        value = form.get(f"item_{item.id}", "") or "0"
        try:
            quantity = int(value)
        except ValueError:
            return None
        if not 0 <= quantity <= MAX_PACKAGE_ITEM_QUANTITY:
            return None
        if quantity > 0:
            contents.append((item, quantity))
    if not contents:
        return None  # a package must include some food or drink
    return name, form.get("description", "").strip(), ticket_quantity, price, contents


def all_food():
    return db.session.scalars(db.select(FoodItem).order_by(FoodItem.name)).all()


@bp.route("/packages")
@admin_required
def manage_packages():
    packages = db.session.scalars(db.select(Package).order_by(Package.name)).all()
    return render_template("admin/manage_packages.html",
                           packages=packages, food=all_food())


@bp.route("/packages/new", methods=["POST"])
@admin_required
def new_package():
    data = read_package_form(request.form, all_food())
    if data is None:
        flash("A name, 0 to 10 tickets, a valid price and at least one food item are required.")
        return redirect(url_for("admin.manage_packages"))
    image_data, image_mime_type, error = read_image("image", FoodItem.MAX_IMAGE_SIZE)
    if error:
        flash(error)
        return redirect(url_for("admin.manage_packages"))
    name, description, ticket_quantity, price, contents = data

    package = Package(name=name, description=description,
                      ticket_quantity=ticket_quantity, price=price,
                      image_data=image_data, image_mime_type=image_mime_type)
    for item, quantity in contents:
        package.items.append(PackageItem(food_item=item, quantity=quantity))
    db.session.add(package)
    db.session.commit()
    flash(f"Package '{name}' added.")
    return redirect(url_for("admin.manage_packages"))


@bp.route("/packages/<int:package_id>/edit")
@admin_required
def edit_package(package_id):
    package = db.get_or_404(Package, package_id)
    # Current quantity of each food item in the package, to fill in the form
    quantities = {item.food_item_id: item.quantity for item in package.items}
    return render_template("admin/edit_package.html", package=package,
                           food=all_food(), quantities=quantities)


@bp.route("/packages/<int:package_id>/edit", methods=["POST"])
@admin_required
def edit_package_post(package_id):
    package = db.get_or_404(Package, package_id)
    data = read_package_form(request.form, all_food())
    if data is None:
        flash("A name, 0 to 10 tickets, a valid price and at least one food item are required.")
        return redirect(url_for("admin.edit_package", package_id=package.id))
    image_data, image_mime_type, error = read_image("image", FoodItem.MAX_IMAGE_SIZE)
    if error:
        flash(error)
        return redirect(url_for("admin.edit_package", package_id=package.id))
    package.name, package.description, package.ticket_quantity, package.price, contents = data
    package.available = "available" in request.form
    if image_data:                      # a new image replaces the old one
        package.image_data, package.image_mime_type = image_data, image_mime_type

    # Update the food of the package: change quantities, add new items, remove the rest
    new_quantities = {item.id: quantity for item, quantity in contents}
    for package_item in list(package.items):
        if package_item.food_item_id in new_quantities:
            package_item.quantity = new_quantities.pop(package_item.food_item_id)
        else:
            package.items.remove(package_item)   # deleted (delete-orphan)
    for item, quantity in contents:
        if item.id in new_quantities:
            package.items.append(PackageItem(food_item=item, quantity=quantity))

    db.session.commit()
    flash(f"Package '{package.name}' updated.")
    return redirect(url_for("admin.manage_packages"))


@bp.route("/packages/<int:package_id>/toggle", methods=["POST"])
@admin_required
def toggle_package(package_id):
    package = db.get_or_404(Package, package_id)
    package.available = not package.available
    db.session.commit()
    flash(f"Package '{package.name}' is now {'available' if package.available else 'hidden'}.")
    return redirect(url_for("admin.manage_packages"))


@bp.route("/packages/<int:package_id>/delete", methods=["POST"])
@admin_required
def delete_package(package_id):
    package = db.get_or_404(Package, package_id)
    if package.booking_packages:
        flash(f"'{package.name}' is used in bookings. Hide it instead.")
        return redirect(url_for("admin.manage_packages"))
    db.session.delete(package)   # its PackageItems are deleted too (cascade)
    db.session.commit()
    flash(f"Package '{package.name}' deleted.")
    return redirect(url_for("admin.manage_packages"))