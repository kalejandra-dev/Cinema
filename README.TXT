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

Asynchronous JavaScript (fetch)
- Seat map: customers choose their exact seats (seat selection is not
  mandatory). Every few seconds it asks the server which seats are taken, so
  seats booked by other people turn grey without reloading the page.
- Movie page: showtimes are grouped in day tabs (Today, Tomorrow...). Changing
  the day loads its showtimes with fetch, without reloading, and shows the
  seats left in each one.
- Staff "Manage showtimes": movie search that suggests movies while typing.

Interactive booking
- Snacks menu in the booking with "- n +" quantity controls, live totals, and
  a check that deals don't include more tickets than the seats chosen.

More complex pricing
- Two kinds of packages: combos (food only, no tickets) and deals (food and
  tickets). The price of a deal changes with the day of the showtime: its food
  price plus its tickets at that day's ticket price.

Extra pages for customers
- "Coming soon": movies with a future release date. Their showtimes can
  already be booked (pre-sale).
- "What's On Today": today's showtimes that have not started yet.
- Public snacks menu, grouped by category (drinks, popcorn, nachos, hot dogs,
  sweets), with an image for every product: a wider selection of food than
  popcorn and drinks.
- Movie page with a YouTube trailer and up to 3 stills.

Confirmation email
- After each booking the customer receives an email with the movie, date,
  screen, seats, packages, food and total (SMTP, configured in .env).

Extra management for staff
- Edit and delete movies (not mandatory), with release date, trailer and
  stills stored in the database.
- Delete showtimes (not mandatory). The showtime list can be filtered by day
  and screen and is split in pages. New showtimes can't be in the past or
  overlap another showtime in the same screen.
- Food: category, size/detail and image; mark items as sold out without
  deleting them.
- Packages: hide them without deleting them.

Visual design
- Own visual identity (Cinema Paradiso logo and fonts), home page carousel,
  and cards that fade in when they scroll into view.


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
  - help set up the first Flask back end: routes, templates, static files and the
    connection between mainpage.py and the SQLAlchemy models (model.py);
  - help with Git (pull, branches, merges, pull requests);
  - write and test the confirmation email, the sign up and showtime
    validation, and the fixes listed above;
  - set up the local environment and update the lab MariaDB;
All the changes were reviewed, tested and merged through pull requests by the
team.

Kelly Alejandra Hernandez used an AI assistant (Claude) to:
  - plan the project structure and write the first README and coordination notes for the team;
  - help with the templates and the CSS (visual design and animations);
  - help build the seat map;
  - help add the fetch features (showtimes by day and live seat map);
  - help turn the snacks menu into a data-driven menu (categories, images, combos and
    deals) with quantity controls, and write the seed-demo command and the SQL
    to update the lab MariaDB without losing data;
  - help fix the problems found
    (hardcoded data, inline CSS and JavaScript, unused files);
  - help with Git (branches, merges, conflicts) and with errors in the local
    environment.
All the changes were reviewed, tested and merged through pull requests by the
team.

Martin used ChatGPT to assist with:

-Understanding Flask, SQLAlchemy, Jinja2, and JavaScript concepts.

-Debugging errors and troubleshooting application issues, many caused by human error

-Reviewing and improving Python, HTML, JavaScript code, primarily the CSS

-Assisting with MariaDB integration, especially with the posters and videos

-Implementing and refining application features, like the carrousels that are everywhere

-Supporting Git workflows, deployment, and testing (first time working with git)

-Improving project documentation and code organization
All the changes were reviewed, tested and merged through pull requests by the
team.