CINEMA PARADISO - Web Applications project
==========================================

Web application for a movie theater with 6 screens. Customers browse the
movies, see their showtimes, and book seats with food and drinks. Management
staff add and edit movies, showtimes, food and drinks, and packages.


AUTHORS
-------
- Martin Georgiev Petrov            NIA 100533603
- Haoqi Duye                        NIA 100550967
- Kelly Alejandra Hernandez         NIA 100553651


CONTRIBUTIONS
-------------
Kelly Alejandra Hernandez
  - Project setup and structure (application factory + blueprints, as in the labs).
  - Templates, CSS and visual design (Cinema Paradiso logo, fonts, animations,
    home page carousel).
  - Seat map and two-step booking with packages and food.
  - Flask-Login sessions, CSRF protection, posters stored in the database.
  - Staff forms for movies, showtimes and food; editing food items.
  - "My bookings" page, showtimes by day and live seat map (fetch).
  - Data-driven snacks menu with quantity controls.

Martin Georgiev Petrov
  - Database models (SQLAlchemy).
  - "Coming soon" and "What's On Today" pages; home page redesign.
  - Snacks menu page and interactive snacks menu in the booking.
  - Ticket price of deals depending on the day of the showtime.
  - Showtime management for many showtimes (filter by day and screen, pages,
    movie search).
  - Movie page with stills carousel, YouTube trailer, director and cast;
    editing movies.
  - Project clean-up.

Haoqi Duye
  - First Flask back end (routes and connection to the models).
  - Booking confirmation email.
  - Validation of the sign up form and of new showtimes.
  - Fixes: email errors, email on computers with non-ASCII names, cards hidden
    in some browsers.
  - Updating the lab MariaDB to the new model and the README documentation.


ADDITIONAL FUNCTIONALITY
------------------------

- Ticket price depends on the day of the week: Monday and Wednesday 5 EUR;
  Tuesday, Thursday and Friday 7 EUR; Saturday and Sunday 11 EUR.
- Packages:
  - Combos (0 tickets): food sold together at one price.
  - Deals (1 or more tickets): food price plus the tickets at the price of
    the showtime's day. A deal can't include more tickets than the seats chosen.
- "Coming soon" page: movies with a future release date; their showtimes can
  already be booked (pre-sale).
- "What's On Today" page: today's showtimes that have not started yet.
- Public snacks menu page, grouped by category (drinks, popcorn, nachos,
  hot dogs, sweets), with images.
- Movie page with trailer (YouTube), director, cast and up to 3 stills.
  Showtimes are shown in day tabs that load with fetch, with the seats left.
- Seat map that refreshes the taken seats every few seconds (fetch), so seats
  booked by other people turn grey without reloading the page.
- Confirmation email after each booking (SMTP, configured in .env). Without an
  email server the email is printed in the terminal.
- "My bookings": upcoming bookings first, then past ones.
- Prices paid are saved with each booking, so later price changes don't
  change old bookings.
- Staff:
  - Edit movies; upload posters and stills (stored in the database).
  - Showtimes: filter by day and screen, pages, movie search. Showtimes can't
    be in the past or overlap another one in the same screen.
  - Food: category, size/detail and image; mark as sold out.
  - Packages: hide or show them.
- Security: CSRF protection in every form; sign up needs a valid email and a
  password of at least 8 characters; only customers can book, only staff can
  use the "Manage" pages.


TEST USERS (lab MariaDB)
------------------------
- Staff:     admin@cinema.com  /  admin
- Customer:  sign up with any email at /register
             (the password must have at least 8 characters).


HOW TO RUN
----------
See README.md (setup, .env, database commands and routes).

  python3 -m venv .venv
  . .venv/bin/activate
  pip install -r requirements.txt
  flask --app=cinema run


USE OF AI
---------
Haoqi Duye used an AI coding assistant (Claude Code) to:
  - set up the first Flask back end: routes, templates, static files and the
    connection between mainpage.py and the SQLAlchemy models (model.py);
  - document in the README how to start the app and create the admin user
    and the ticket prices;
  - help with Git (pull, branches, merges, pull requests);
  - write and test the confirmation email, the sign up and showtime
    validation, and the fixes listed above;
  - set up the local environment and update the lab MariaDB;
All the changes were reviewed, tested and merged through pull requests by the
team.

[COMPLETE: use of AI by Martin Georgiev Petrov]
[COMPLETE: use of AI by Kelly Alejandra Hernandez]
