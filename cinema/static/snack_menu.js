
// Interactive snack menu.
//
// Clicking a price adds one item.
// Only the menu total changes visually.
//
// Prices and quantities are submitted to Flask.
// Flask independently calculates the final booking price.

document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("booking-snacks-form");
    if (!form) return;

    const MAX_QUANTITY = 10;
    const seats = Number(form.dataset.seats);

    const totalText = document.getElementById("snack-total");

    const inputs = Array.from(
        form.querySelectorAll("input[data-snack-qty]")
    );

    const inputByName = new Map(
        inputs.map(input => [input.name, input])
    );

    function quantity(input) {
        const value = Number.parseInt(input.value, 10);

        if (!Number.isFinite(value)) return 0;

        return Math.max(0, Math.min(value, MAX_QUANTITY));
    }

    function includedTickets() {
        let tickets = 0;

        inputs.forEach(input => {
            tickets += quantity(input) *
                Number(input.dataset.tickets || 0);
        });

        return tickets;
    }

    function updateTotal() {
        let cents = 0;

        inputs.forEach(input => {
            const priceCents = Number(input.dataset.priceCents);
            cents += quantity(input) * priceCents;
        });

        totalText.textContent = `€${(cents / 100).toFixed(2)}`;
    }

    form.querySelectorAll("[data-add-snack]").forEach(button => {
        button.addEventListener("click", () => {
            const input = inputByName.get(button.dataset.addSnack);

            if (!input) return;

            const currentQuantity = quantity(input);

            // Maximum 10 of any individual product.
            if (currentQuantity >= MAX_QUANTITY) return;

            const ticketsInItem = Number(input.dataset.tickets || 0);

            // Ticket-inclusive deals cannot exceed selected seats.
            if (includedTickets() + ticketsInItem > seats) return;

            input.value = currentQuantity + 1;

            // The ONLY visible update.
            updateTotal();
        });
    });

    // Restore the subtotal when editing an existing order.
    updateTotal();
});
