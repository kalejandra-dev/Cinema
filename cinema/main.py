import datetime
from decimal import Decimal
from itertools import groupby

import flask_login
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, abort, jsonify, session
)
from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError

from . import db
from .auth import customer_required
from .mail import send_booking_confirmation
from .model import (
    Movie, MovieStill, Showtime, Booking, BookedSeat, BookingItem, BookingPackage,
    FoodItem, FoodCategory, Package, TicketPrice,
)

bp = Blueprint("main", __name__)
MAX_QUANTITY = 10       # per food item or package in a booking (max="10" in the templates)
DAYS_AHEAD = 14         # the billboard shows showtimes from now to 14 days ahead


def not_started():
    """SQL condition for showtimes that have not started yet.
    Use it inside .where(...)."""
    now = datetime.datetime.now()
    return or_(Showtime.date > now.date(),
               and_(Showtime.date == now.date(), Showtime.time > now.time()))


def upcoming():
    """SQL condition for showtimes that have not started yet and are
    at most DAYS_AHEAD days from today."""
    last_day = datetime.date.today() + datetime.timedelta(days=DAYS_AHEAD)
    return and_(not_started(), Showtime.date <= last_day)

def movie_showtime_filter(movie):
    """Coming soon movies show all their showtimes (pre-sale), the rest only DAYS_AHEAD."""
    if movie.is_coming_soon:
        return not_started()
    return upcoming()


def released():
    """SQL condition for movies that are not "coming soon" (already released)."""
    return or_(Movie.release_date == None,  # noqa: E711
               Movie.release_date <= datetime.date.today())

def has_started(showtime):
    return datetime.datetime.combine(showtime.date, showtime.time) <= datetime.datetime.now()

def ticket_price_for(showtime):
    """Price per seat, taken from TicketPrice by day of the week."""
    tp = db.session.get(TicketPrice, showtime.date.weekday())
    return tp.price if tp else Decimal("8.00")


def package_price_for(package, price_per_seat):
    """Total unit price charged for a package at a particular screening.

    Package.price stores only the package's discounted food component.
    A package with zero tickets keeps its fixed food-only price.
    A deal with tickets adds those tickets at this screening's weekday rate.
    """
    return package.price + price_per_seat * package.ticket_quantity

def taken_seats(showtime):
    """Labels of the seats already booked for a showtime, e.g. {"A1", "C5"}."""
    query = db.select(BookedSeat).where(BookedSeat.showtime_id == showtime.id)
    return {seat.label for seat in db.session.scalars(query)}


def all_seats(screen):
    """Labels of every seat in the room, e.g. {"A1", ..., "J10"}."""
    return {f"{row}{number}"
            for row, numbers in screen.seat_layout()
            for number in numbers}

def read_quantities(form, prefix, things):
    """Read the <prefix>_<id> inputs of the booking form (food_3, package_1...).

    Returns a list of (thing, quantity) with quantity > 0,
    or None if some quantity is not valid.
    """
    chosen = []
    for thing in things:
        value = form.get(f"{prefix}_{thing.id}", "") or "0"
        try:
            quantity = int(value)
        except ValueError:
            return None
        if quantity < 0 or quantity > MAX_QUANTITY:
            return None
        if quantity > 0:
            chosen.append((thing, quantity))
    return chosen


def available_packages():
    packages = db.session.scalars(db.select(Package).order_by(Package.price)).all()
    return [package for package in packages if package.is_available]


def available_food():
    return db.session.scalars(
        db.select(FoodItem).where(FoodItem.available == True)  # noqa: E712
        .order_by(FoodItem.name)
    ).all()


def snack_menu(food, packages):
    """Organise the menu for the templates, from the database.

    sections: [(FoodCategory, [[items of a group], ...]), ...] in category order,
              e.g. (drinks, [[Drink - Small, Drink - Medium, Drink - Large]])
    combos:   [[packages of a group], ...]  packages without tickets
    deals:    [package, ...]                packages with tickets
    """
    food = sorted(food, key=lambda item: (item.category.value, item.group, item.price))
    sections = []
    for category, items in groupby(food, key=lambda item: item.category):
        groups = [list(group) for _, group in groupby(items, key=lambda item: item.group)]
        sections.append((category, groups))

    # Combos keep the order in which they were created, grouped by name ("Popcorn Combo - Small"...)
    combo_groups = {}
    for package in sorted((p for p in packages if not p.is_deal), key=lambda p: p.id):
        combo_groups.setdefault(package.group, []).append(package)
    combo_groups = [sorted(group, key=lambda p: p.price) for group in combo_groups.values()]
    deals = sorted((p for p in packages if p.is_deal), key=lambda p: p.price)
    return sections, combo_groups, deals


def get_snack_cart(showtime_id, seats):
    """Retrieve the current user's cart for these seats and showtime."""
    cart = session.get("snack_cart") or {}

    if (
        cart.get("user_id") != flask_login.current_user.id
        or cart.get("showtime_id") != showtime_id
        or cart.get("seats") != sorted_seats(seats)
    ):
        return {"food": {}, "packages": {}}

    return {
        "food": cart.get("food", {}),
        "packages": cart.get("packages", {}),
    }



def check_seats(showtime, seats):
    """Return an error message, or None if all these seats can be booked."""
    if not seats:
        return "Please choose at least one seat."
    if not seats <= all_seats(showtime.screen):
        return "Some of those seats don't exist."
    already_taken = seats & taken_seats(showtime)
    if already_taken:
        return "Sorry, these seats are already taken: " + ", ".join(sorted(already_taken))
    return None


def sorted_seats(seats):
    """Seat labels in order: A1, A2, ..., A10, B1..."""
    return sorted(seats, key=lambda label: (label[0], int(label[1:])))


def showtime_started(showtime):
    flash("This showtime has already started. Please choose another one.")
    return redirect(url_for("main.movie_detail", movie_id=showtime.movie_id))

# ====== Public pages ======


@bp.route("/")
def index():
    showing = db.select(Showtime.movie_id).where(upcoming())

    # Unreleased movies are only in the "Coming soon" page
    query = db.select(Movie).where(Movie.id.in_(showing)).where(released())

    movies = db.session.scalars(
        query.order_by(Movie.title)
    ).all()

    return render_template("main/index.html", movies=movies)


@bp.route("/whats-on")
def whats_on():
    # Get the current date and time
    now = datetime.datetime.now()

    # Only today's screenings that have NOT started
    query = (
        db.select(Showtime)
        .where(Showtime.date == now.date())
        .where(Showtime.time > now.time())
        .order_by(Showtime.time)
    )

    showtimes = db.session.scalars(query).all()

    # Group all remaining screenings by movie
    grouped = {}

    for showtime in showtimes:
        movie = showtime.movie

        if movie.id not in grouped:
            grouped[movie.id] = {
                "movie": movie,
                "showtimes": []
            }

        grouped[movie.id]["showtimes"].append(showtime)

    return render_template(
        "main/whats_on.html",
        programmes=list(grouped.values()),
        today=now.date()
    )




@bp.route("/coming-soon")
def coming_soon():
    """Movies whose release date is in the future."""
    query = (
        db.select(Movie)
        .where(Movie.release_date > datetime.date.today())
        .order_by(Movie.release_date, Movie.title)
    )
    movies = db.session.scalars(query).all()
    return render_template("main/coming_soon.html", movies=movies)



@bp.route("/snacks")
def snacks():
    """Public snacks menu with starting prices for ticket deals"""
    food = db.session.scalars(db.select(FoodItem)).all()
    packages = db.session.scalars(db.select(Package)).all()

    sections, combos, deals = snack_menu(food, packages)

    # Finding the cheapest ticket price configured in the database, which is 5 euros on monday and wednesday
    ticket_prices = db.session.scalars(
        db.select(TicketPrice.price)
    ).all()

    if not ticket_prices:
        abort(503, description="Ticket prices are not configured.")

    lowest_ticket_price = min(ticket_prices)

    # Starting deal price = food component + included tickets
    starting_deal_prices = {
        deal.id: package_price_for(deal, lowest_ticket_price)
        for deal in deals
    }

    return render_template(
        "main/snacks.html",
        sections=sections,
        combos=combos,
        deals=deals,
        starting_deal_prices=starting_deal_prices,
    )


@bp.route("/food/<int:food_id>/image")
def food_image(food_id):
    item = db.get_or_404(FoodItem, food_id)
    if not item.image_data:
        abort(404, f"Food item {food_id} does not have an image")
    return item.image_data, 200, {"Content-Type": item.image_mime_type}


@bp.route("/package/<int:package_id>/image")
def package_image(package_id):
    package = db.get_or_404(Package, package_id)
    if not package.image_data:
        abort(404, f"Package {package_id} does not have an image")
    return package.image_data, 200, {"Content-Type": package.image_mime_type}


def day_label(day):
    """'Today', 'Tomorrow' or a short date like 'Wed 25 Nov'."""
    today = datetime.date.today()
    if day == today:
        return "Today"
    if day == today + datetime.timedelta(days=1):
        return "Tomorrow"
    return day.strftime("%a %d %b")


def showtimes_on(movie, day):
    """Upcoming showtimes of a movie on one day, in order."""
    query = (
        db.select(Showtime)
        .where(Showtime.movie_id == movie.id)
        .where(Showtime.date == day)
        .where(movie_showtime_filter(movie))
        .order_by(Showtime.time)
    )
    return db.session.scalars(query).all()


def seats_left(showtime):
    return showtime.screen.capacity - len(taken_seats(showtime))


@bp.route("/movie/<int:movie_id>")
def movie_detail(movie_id):
    movie = db.get_or_404(Movie, movie_id)
    # Days (in the next DAYS_AHEAD days) with at least one showtime of this movie
    query = (
        db.select(Showtime.date)
        .where(Showtime.movie_id == movie.id)
        .where(movie_showtime_filter(movie))
        .distinct()
        .order_by(Showtime.date)
    )
    days = db.session.scalars(query).all()

    # Selected day: ?date=YYYY-MM-DD in the URL, or the first day with showtimes
    selected_day = days[0] if days else None
    try:
        requested = datetime.date.fromisoformat(request.args.get("date", ""))
        if requested in days:
            selected_day = requested
    except ValueError:
        pass

    showtimes = showtimes_on(movie, selected_day) if selected_day else []
    return render_template(
        "main/movie_detail.html", movie=movie,
        days=[(day, day_label(day)) for day in days],
        selected_day=selected_day, showtimes=showtimes, seats_left=seats_left,
    )


# ====== JSON for JavaScript (fetch) ======

@bp.route("/movie/<int:movie_id>/showtimes")
def movie_showtimes(movie_id):
    """Showtimes of a movie on one day (?date=YYYY-MM-DD), as JSON.
    Used by showtimes.js to change the day without reloading the page."""
    movie = db.get_or_404(Movie, movie_id)
    try:
        day = datetime.date.fromisoformat(request.args.get("date", ""))
    except ValueError:
        return jsonify(error="Invalid date"), 400

    user = flask_login.current_user
    can_book = not (user.is_authenticated and user.is_staff)
    showtimes = []
    for showtime in showtimes_on(movie, day):
        showtimes.append({
            "id": showtime.id,
            "time": showtime.time.strftime("%H:%M"),
            "screen": showtime.screen.name,
            "seats_left": seats_left(showtime),
            "booking_url": url_for("main.booking", showtime_id=showtime.id),
        })
    return jsonify(date=day.isoformat(), can_book=can_book, showtimes=showtimes)


@bp.route("/booking/<int:showtime_id>/taken")
@customer_required
def taken_seats_json(showtime_id):
    """Seats already booked for a showtime, as JSON.
    Used by seat_map.js to update the seat map every few seconds."""
    showtime = db.get_or_404(Showtime, showtime_id)
    return jsonify(taken=sorted_seats(taken_seats(showtime)))


@bp.route("/movie/<int:movie_id>/still/<int:position>")
def movie_still(movie_id, position):
    """Serve one of the three movie stills stored in MariaDB/SQLite."""
    if position not in (1, 2, 3):
        abort(404)
    still = db.session.scalar(
        db.select(MovieStill).where(
            MovieStill.movie_id == movie_id,
            MovieStill.position == position,
        )
    )
    if not still:
        abort(404)
    return still.image_data, 200, {"Content-Type": still.image_mime_type}


@bp.route("/movie/<int:movie_id>/poster")
def movie_poster(movie_id):
    movie = db.get_or_404(Movie, movie_id)
    if not movie.poster_data:
        abort(404, f"Movie {movie_id} does not have a poster")
    return (
        movie.poster_data,
        200,
        {"Content-Type": movie.poster_mime_type},
    )


# ====== Bookings ======

# Booking has two steps:
#   1. booking:      choose the seats (GET, the form sends them to step 2 in the URL)
#   2. booking_food: choose packages and food (GET, seats come as ?seats=C5&seats=C6)
#   confirm_booking: saves the booking (POST, seats come again in hidden fields)

@bp.route("/booking/<int:showtime_id>")
@customer_required
def booking(showtime_id):
    showtime = db.get_or_404(Showtime, showtime_id)
    if has_started(showtime):
        return showtime_started(showtime)
    # Seats already chosen, when coming back from step 2 with "Change seats"
    selected = set(request.args.getlist("seats"))
    return render_template("main/booking.html", showtime=showtime,
                           price_per_seat=ticket_price_for(showtime),
                           taken=taken_seats(showtime), selected=selected)



@bp.route("/booking/<int:showtime_id>/food")
@customer_required
def booking_food(showtime_id):
    showtime = db.get_or_404(Showtime, showtime_id)
    if has_started(showtime):
        return showtime_started(showtime)

    seats = set(request.args.getlist("seats"))
    error = check_seats(showtime, seats)
    if error:
        flash(error)
        return redirect(url_for("main.booking", showtime_id=showtime.id))

    seats = sorted_seats(seats)
    food = available_food()
    packages = available_packages()
    cart = get_snack_cart(showtime.id, seats)

    selected_food = [
        (item, cart["food"][str(item.id)])
        for item in food
        if cart["food"].get(str(item.id), 0) > 0
    ]
    selected_packages = [
        (package, cart["packages"][str(package.id)])
        for package in packages
        if cart["packages"].get(str(package.id), 0) > 0
    ]

    price_per_seat = ticket_price_for(showtime)
    package_prices = {
        package.id: package_price_for(package, price_per_seat)
        for package in packages
    }

    package_tickets = sum(
        package.ticket_quantity * quantity
        for package, quantity in selected_packages
    )
    tickets_total = max(len(seats) - package_tickets, 0) * price_per_seat

    food_total = sum(
        (item.price * quantity for item, quantity in selected_food),
        Decimal("0.00")
    )
    packages_total = sum(
        (package_prices[package.id] * quantity
         for package, quantity in selected_packages),
        Decimal("0.00")
    )
    booking_total = tickets_total + food_total + packages_total

    return render_template(
        "main/booking_food.html",
        showtime=showtime,
        seats=seats,
        price_per_seat=price_per_seat,
        food=food,
        packages=packages,
        cart=cart,
        selected_food=selected_food,
        selected_packages=selected_packages,
        package_prices=package_prices,
        tickets_total=tickets_total,
        food_total=food_total,
        packages_total=packages_total,
        booking_total=booking_total,
    )


@bp.route("/booking/<int:showtime_id>/snacks", methods=["GET", "POST"])
@customer_required
def booking_snacks(showtime_id):
    showtime = db.get_or_404(Showtime, showtime_id)
    if has_started(showtime):
        return showtime_started(showtime)

    if request.method == "POST":
        seats = set(request.form.getlist("seats"))
    else:
        seats = set(request.args.getlist("seats"))

    error = check_seats(showtime, seats)
    if error:
        flash(error)
        return redirect(url_for("main.booking", showtime_id=showtime.id))

    seats = sorted_seats(seats)
    food = available_food()
    packages = available_packages()

    if request.method == "POST":
        chosen_food = read_quantities(request.form, "food", food)
        chosen_packages = read_quantities(request.form, "package", packages)

        if chosen_food is None or chosen_packages is None:
            flash("Invalid snack quantity.")
            return redirect(url_for(
                "main.booking_snacks", showtime_id=showtime.id, seats=seats
            ))

        package_tickets = sum(
            package.ticket_quantity * quantity
            for package, quantity in chosen_packages
        )
        if package_tickets > len(seats):
            flash(
                f"Your deals include {package_tickets} tickets, but you chose "
                f"{len(seats)} seat{'s' if len(seats) != 1 else ''}."
            )
            return redirect(url_for(
                "main.booking_snacks", showtime_id=showtime.id, seats=seats
            ))

        # Remember only IDs and quantities, never browser-supplied prices.
        session["snack_cart"] = {
            "user_id": flask_login.current_user.id,
            "showtime_id": showtime.id,
            "seats": seats,
            "food": {
                str(item.id): quantity for item, quantity in chosen_food
            },
            "packages": {
                str(package.id): quantity
                for package, quantity in chosen_packages
            },
        }
        return redirect(url_for(
            "main.booking_food", showtime_id=showtime.id, seats=seats
        ))

    sections, combos, deals = snack_menu(food, packages)
    price_per_seat = ticket_price_for(showtime)
    package_prices = {
        package.id: package_price_for(package, price_per_seat)
        for package in packages
    }

    return render_template(
        "main/booking_snacks.html",
        showtime=showtime,
        seats=seats,
        sections=sections,
        combos=combos,
        deals=deals,
        cart=get_snack_cart(showtime.id, seats),
        price_per_seat=price_per_seat,
        package_prices=package_prices,
    )


@bp.route("/booking/<int:showtime_id>/confirm", methods=["POST"])
@customer_required
def confirm_booking(showtime_id):
    showtime = db.get_or_404(Showtime, showtime_id)
    if has_started(showtime):
        return showtime_started(showtime)

    seats = set(request.form.getlist("seats"))
    error = check_seats(showtime, seats)
    if error:
        flash(error)
        return redirect(url_for("main.booking", showtime_id=showtime.id))

    back_to_food = url_for(
        "main.booking_food", showtime_id=showtime.id,
        seats=sorted_seats(seats)
    )

    if "skip_food" in request.form:
        chosen_food, chosen_packages = [], []
    else:
        chosen_food = read_quantities(request.form, "food", available_food())
        chosen_packages = read_quantities(
            request.form, "package", available_packages()
        )
        if chosen_food is None or chosen_packages is None:
            flash(f"Quantities must be between 0 and {MAX_QUANTITY}.")
            return redirect(back_to_food)

    package_tickets = sum(
        package.ticket_quantity * quantity
        for package, quantity in chosen_packages
    )
    if package_tickets > len(seats):
        flash(
            f"Your packages include {package_tickets} tickets, but you chose "
            f"{len(seats)} seat{'s' if len(seats) != 1 else ''}."
        )
        return redirect(back_to_food)

    # Use the authoritative weekday price and current package food price.
    price_per_seat = ticket_price_for(showtime)
    new_booking = Booking(
        user_id=flask_login.current_user.id,
        showtime_id=showtime.id,
        num_seats=len(seats),
        total_price=price_per_seat * (len(seats) - package_tickets),
    )

    for label in seats:
        new_booking.seats.append(BookedSeat(
            showtime_id=showtime.id,
            seat_row=label[0],
            seat_number=int(label[1:]),
        ))

    for package, quantity in chosen_packages:
        # Save the FULL actual price paid, including tickets.
        # Historical booking prices therefore remain correct if rates change.
        charged_price = package_price_for(package, price_per_seat)
        new_booking.packages.append(BookingPackage(
            package_id=package.id,
            quantity=quantity,
            price=charged_price,
        ))
        new_booking.total_price += charged_price * quantity

    for item, quantity in chosen_food:
        new_booking.items.append(BookingItem(
            food_item_id=item.id,
            quantity=quantity,
            price=item.price,
        ))
        new_booking.total_price += item.price * quantity

    db.session.add(new_booking)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        flash("Sorry, one of those seats was just taken. Please choose again.")
        return redirect(url_for("main.booking", showtime_id=showtime.id))

    session.pop("snack_cart", None)
    flash("Booking confirmed. Enjoy the movie!")
    email_sent = send_booking_confirmation(new_booking)
    if email_sent is True:
        flash(f"We sent the details to {flask_login.current_user.email}.")
    elif email_sent is False:
        flash("We couldn't send the confirmation email, but your booking is saved.")
    return redirect(url_for("main.my_bookings"))


@bp.route("/my_bookings")
@customer_required
def my_bookings():
    mine = (
        db.select(Booking)
        .join(Booking.showtime)
        .where(Booking.user_id == flask_login.current_user.id)
    )
    # Bookings for showtimes that haven't started yet go first (shown prominently)
    upcoming_bookings = db.session.scalars(
        mine.where(not_started()).order_by(Showtime.date, Showtime.time)
    ).all()
    past_bookings = db.session.scalars(
        mine.where(~not_started()).order_by(Showtime.date.desc(), Showtime.time.desc())
    ).all()
    return render_template("main/my_bookings.html",
                           upcoming_bookings=upcoming_bookings,
                           past_bookings=past_bookings)