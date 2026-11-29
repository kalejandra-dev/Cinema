# SQLAlchemy DATABASE SCRIPT
import enum
import datetime
from decimal import Decimal
from typing import Optional
import flask_login

from sqlalchemy import String, ForeignKey, Enum, Numeric, DateTime, func, UniqueConstraint, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.mysql import MEDIUMBLOB

from . import db



class Movie(db.Model):

    __tablename__ = "movie"

    MAX_POSTER_SIZE = 2 * 1024 * 1024  # maximum poster size: 2 MiB
    id: Mapped[int] = mapped_column(primary_key=True)

    title: Mapped[str] = mapped_column(String(200))

    synopsis: Mapped[str] = mapped_column(String(2000))

    duration: Mapped[int] = mapped_column()

    age_rating: Mapped[str] = mapped_column(String(20))

    poster_mime_type: Mapped[Optional[str]] = mapped_column(String(128))

    poster_data: Mapped[Optional[bytes]] = mapped_column(
        LargeBinary(MAX_POSTER_SIZE)
    )

    genre: Mapped[str] = mapped_column(String(100))

    # Premiere date. If it is in the future, the movie is shown in "Coming soon"
    release_date: Mapped[Optional[datetime.date]] = mapped_column()

    # Optional movie-page presentation metadata.
    director: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    cast_members: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    trailer_youtube_id: Mapped[Optional[str]] = mapped_column(String(11), nullable=True)

    stills: Mapped[list["MovieStill"]] = relationship(
        back_populates="movie",
        cascade="all, delete-orphan",
        order_by="MovieStill.position",
    )

    showtimes: Mapped[list["Showtime"]] = relationship(
        back_populates="movie"
    )

    @property
    def is_coming_soon(self):
        return self.release_date is not None and self.release_date > datetime.date.today()

class MovieStill(db.Model):
    """Up to three film stills, stored as separate database images."""

    __tablename__ = "movie_still"
    __table_args__ = (
        UniqueConstraint("movie_id", "position", name="uq_movie_still_position"),
    )

    MAX_STILL_SIZE = 2 * 1024 * 1024

    id: Mapped[int] = mapped_column(primary_key=True)
    movie_id: Mapped[int] = mapped_column(ForeignKey("movie.id"))
    position: Mapped[int] = mapped_column()
    image_mime_type: Mapped[str] = mapped_column(String(128))
    image_data: Mapped[bytes] = mapped_column(
        LargeBinary(MAX_STILL_SIZE)
        .with_variant(MEDIUMBLOB(), "mysql")
        .with_variant(MEDIUMBLOB(), "mariadb")
    )

    movie: Mapped["Movie"] = relationship(back_populates="stills")


class Screen(db.Model):

    __tablename__= "screen"

    id: Mapped[int] = mapped_column(primary_key = True)

    name: Mapped[str] = mapped_column(String(50), unique=True)

    capacity: Mapped[int] = mapped_column()

    showtimes: Mapped[list["Showtime"]] = relationship(
        back_populates="screen"
    )
    SEATS_PER_ROW = 10

    def seat_layout(self):
        """Rows of the room built from its capacity.

        Returns a list like [("A", [1, 2, ..., 10]), ("B", [1, ..., 10]), ...].
        The last row is shorter if capacity is not a multiple of SEATS_PER_ROW.
        """
        layout = []
        remaining = self.capacity
        row_index = 0
        while remaining > 0:
            seats_in_row = min(self.SEATS_PER_ROW, remaining)
            row_letter = chr(ord("A") + row_index)
            layout.append((row_letter, list(range(1, seats_in_row + 1))))
            remaining -= seats_in_row
            row_index += 1
        return layout


class Showtime(db.Model):

    __tablename__ = "showtime"

    id: Mapped[int] = mapped_column(primary_key=True)

    movie_id: Mapped[int] = mapped_column(
        ForeignKey("movie.id")
    )

    screen_id: Mapped[int] = mapped_column(
        ForeignKey("screen.id")
    )

    date: Mapped[datetime.date] = mapped_column()

    time: Mapped[datetime.time] = mapped_column()

    bookings: Mapped[list["Booking"]] = relationship(
        back_populates="showtime"
    )

    movie: Mapped["Movie"] = relationship(
        back_populates="showtimes"
    )

    screen: Mapped["Screen"] = relationship(
        back_populates="showtimes"
    )   


class UserRole(enum.Enum):
    customer = 1
    management_staff = 2

class User(flask_login.UserMixin, db.Model):
    __tablename__ = "user"

    id: Mapped[int] = mapped_column(primary_key=True)

    email: Mapped[str] = mapped_column(
        String(128), unique=True
    )

    password_hash: Mapped[str] = mapped_column(
        String(255)
    )

    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole)
    )

    bookings: Mapped[list["Booking"]] = relationship(
        back_populates="user"
    )
    @property
    def is_staff(self):
        return self.role == UserRole.management_staff


class Booking(db.Model):
    __tablename__="booking"

    id: Mapped[int] = mapped_column(primary_key=True)

    user_id: Mapped[int] = mapped_column(
        ForeignKey("user.id")
    )

    showtime_id: Mapped[int] = mapped_column(
        ForeignKey("showtime.id")
    )

    num_seats: Mapped[int] = mapped_column()

    total_price: Mapped[Decimal] = mapped_column(
        Numeric(10,2)
    )

    booking_date: Mapped[datetime.datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    user: Mapped["User"] = relationship(
        back_populates = "bookings"
    )

    showtime: Mapped["Showtime"] = relationship(
        back_populates="bookings"
    )

    items: Mapped[list["BookingItem"]] = relationship(
        back_populates="booking"
    ) 

    packages: Mapped[list["BookingPackage"]] = relationship(
        back_populates="booking"
    )
    
    seats: Mapped[list["BookedSeat"]] = relationship(
        back_populates="booking",
        cascade="all, delete-orphan"
    )  

class BookedSeat(db.Model):
    __tablename__ = "booked_seat"
    # The same seat cannot be booked twice for the same showtime
    __table_args__ = (
        UniqueConstraint("showtime_id", "seat_row", "seat_number"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    booking_id: Mapped[int] = mapped_column(
        ForeignKey("booking.id")
    )

    showtime_id: Mapped[int] = mapped_column(
        ForeignKey("showtime.id")
    )

    seat_row: Mapped[str] = mapped_column(String(2))

    seat_number: Mapped[int] = mapped_column()

    booking: Mapped["Booking"] = relationship(
        back_populates="seats"
    )

    @property
    def label(self):
        return f"{self.seat_row}{self.seat_number}"


def name_group(name):
    """'Drink - Small' -> 'Drink'. Items with the same group are shown together."""
    return name.split(" - ", 1)[0]


def name_label(name):
    """'Drink - Small' -> 'Small'. The short name shown inside its group."""
    return name.split(" - ", 1)[-1]


class FoodCategory(enum.Enum):
    """Sections of the snacks menu, in the order they are shown."""
    drinks = 1
    popcorn = 2
    nachos = 3
    hot_dogs = 4
    sweets = 5
    other = 6

    @property
    def title(self):
        return self.name.replace("_", " ").title()   # hot_dogs -> 'Hot Dogs'


class FoodItem(db.Model):
    __tablename__ = "food_item"
    MAX_IMAGE_SIZE = 2 * 1024 * 1024  # maximum image size: 2 MiB

    id: Mapped[int] = mapped_column(primary_key=True)

    # Names like "Drink - Small": "Drink" groups the sizes, "Small" is shown in the menu
    name: Mapped[str] = mapped_column(String(100))

    description: Mapped[str] = mapped_column(String(500))

    category: Mapped[FoodCategory] = mapped_column(
        Enum(FoodCategory), default=FoodCategory.other
    )

    detail: Mapped[str] = mapped_column(String(100), default="")   # e.g. "750 ml"

    price: Mapped[Decimal] = mapped_column(
        Numeric(10,2)
    )

    available: Mapped[bool] = mapped_column(default=True)

    image_mime_type: Mapped[Optional[str]] = mapped_column(String(128))

    image_data: Mapped[Optional[bytes]] = mapped_column(
        LargeBinary(MAX_IMAGE_SIZE)
    )

    @property
    def group(self):
        return name_group(self.name)

    @property
    def label(self):
        return name_label(self.name)

    package_items: Mapped[list["PackageItem"]] = relationship(
        back_populates = "food_item"
    )

    booking_items: Mapped[list["BookingItem"]] = relationship(
        back_populates="food_item"
    )


class Package(db.Model):
    
    __tablename__="package"

    id:Mapped[int] = mapped_column(primary_key=True)

    name: Mapped[str] = mapped_column(String(100))

    description: Mapped[str] = mapped_column(String(500))

    ticket_quantity: Mapped[int] = mapped_column()

    price: Mapped[Decimal] = mapped_column(
        Numeric(10,2)
    )

    available: Mapped[bool] = mapped_column(default=True)

    image_mime_type: Mapped[Optional[str]] = mapped_column(String(128))

    image_data: Mapped[Optional[bytes]] = mapped_column(
        LargeBinary(FoodItem.MAX_IMAGE_SIZE)
    )

    # delete-orphan: removing a PackageItem from package.items deletes its row
    items: Mapped[list["PackageItem"]] = relationship(
        back_populates="package",
        cascade="all, delete-orphan"
    )

    booking_packages: Mapped[list["BookingPackage"]] = relationship(
        back_populates="package"
    )

    @property
    def is_available(self):
        """It can be booked: not hidden by staff and none of its food is sold out."""
        return self.available and all(item.food_item.available for item in self.items)

    @property
    def group(self):
        return name_group(self.name)

    @property
    def label(self):
        return name_label(self.name)

    @property
    def is_deal(self):
        """Deals include tickets; combos (0 tickets) are only food, cheaper together."""
        return self.ticket_quantity > 0

    @property
    def food_value(self):
        """What its food would cost bought item by item."""
        return sum((item.food_item.price * item.quantity for item in self.items), Decimal("0"))

    def normal_price(self, ticket_price):
        """What everything in the package would cost separately, with that ticket price."""
        return self.food_value + ticket_price * self.ticket_quantity

    @property
    def contents(self):
        """Text like '2 tickets + 1 × Popcorn, 2 × Soda'."""
        food = ", ".join(f"{item.quantity} × {item.food_item.name}" for item in self.items)
        if not self.is_deal:
            return food
        tickets = f"{self.ticket_quantity} ticket{'s' if self.ticket_quantity != 1 else ''}"
        return f"{tickets} + {food}" if food else tickets


class PackageItem(db.Model):

    __tablename__ = "package_item"

    package_id: Mapped[int] = mapped_column(
        ForeignKey("package.id"),
        primary_key=True
    )

    food_item_id: Mapped[int] = mapped_column(
        ForeignKey("food_item.id"),
        primary_key=True
    )

    quantity: Mapped[int] = mapped_column()

    package: Mapped["Package"] = relationship(
        back_populates="items"
    )

    food_item: Mapped["FoodItem"] = relationship(
        back_populates="package_items"
    )




class BookingItem(db.Model):
    __tablename__ = "booking_item"

    booking_id: Mapped[int] = mapped_column(
        ForeignKey("booking.id"),
        primary_key=True
    )

    food_item_id: Mapped[int] = mapped_column(
        ForeignKey("food_item.id"),
        primary_key=True
    )

    quantity: Mapped[int] = mapped_column()

    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2)
    )

    booking: Mapped["Booking"] = relationship(
        back_populates="items"
    )

    food_item: Mapped["FoodItem"] = relationship(
        back_populates="booking_items"
    )


class BookingPackage(db.Model):
    __tablename__ = "booking_package"

    booking_id: Mapped[int] = mapped_column(
        ForeignKey("booking.id"),
        primary_key=True
    )

    package_id: Mapped[int] = mapped_column(
        ForeignKey("package.id"),
        primary_key=True
    )

    quantity: Mapped[int] = mapped_column()

    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2)
    )

    booking: Mapped["Booking"] = relationship(
        back_populates="packages"
    )

    package: Mapped["Package"] = relationship(
        back_populates="booking_packages"
    )



class TicketPrice(db.Model):
    __tablename__ = "ticket_price"

    day_of_week: Mapped[int] = mapped_column(
        primary_key=True
    )

    price: Mapped[Decimal] = mapped_column(
        Numeric(10, 2)
    )

    
