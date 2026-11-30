// Interactive snack menu in the booking: a "− n +" control under every product.
// It shows how many of each product you are taking, the number of items and the
// menu total, and highlights the chosen products.
// Deals include tickets, so it doesn't let them include more tickets than seats.
// Flask checks everything again and calculates the final price.
document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("booking-snacks-form");
    if (!form) return;

    const MAX_QUANTITY = 10;
    const seats = Number(form.dataset.seats);
    const inputs = Array.from(form.querySelectorAll("input[data-snack-qty]"));
    const countText = document.getElementById("snack-count");
    const totalText = document.getElementById("snack-total");
    const warning = document.getElementById("snack-warning");

    function quantity(input) {
        const value = Number.parseInt(input.value, 10);
        if (!Number.isFinite(value)) return 0;
        return Math.max(0, Math.min(value, MAX_QUANTITY));
    }

    function includedTickets() {
        return inputs.reduce(
            (tickets, input) => tickets + quantity(input) * Number(input.dataset.tickets || 0), 0);
    }

    function showWarning(text) {
        warning.textContent = text;
        warning.hidden = !text;
    }

    function update() {
        let items = 0;
        let cents = 0;
        inputs.forEach((input) => {
            const n = quantity(input);
            items += n;
            cents += n * Number(input.dataset.priceCents);
            // highlight the product while it has some quantity
            const product = input.closest(".snacks-option, .snacks-candy-item, .snacks-deal-panel");
            if (product) product.classList.toggle("is-selected", n > 0);
        });
        countText.textContent = items;
        totalText.textContent = `€${(cents / 100).toFixed(2)}`;
    }

    // Change the quantity of one product, keeping 0..10 and the deal tickets <= seats
    function setQuantity(input, wanted) {
        let n = Math.max(0, Math.min(wanted, MAX_QUANTITY));
        const ticketsEach = Number(input.dataset.tickets || 0);
        showWarning("");
        if (ticketsEach > 0) {
            const otherTickets = includedTickets() - quantity(input) * ticketsEach;
            const allowed = Math.floor((seats - otherTickets) / ticketsEach);
            if (n > allowed) {
                n = Math.max(allowed, 0);
                showWarning(`Your deals can include at most ${seats} ticket${seats === 1 ? "" : "s"} `
                    + `(the seats you chose).`);
            }
        }
        input.value = n;
        update();
    }

    form.querySelectorAll("[data-stepper]").forEach((stepper) => {
        const input = stepper.querySelector("input[data-snack-qty]");
        stepper.querySelectorAll("[data-step]").forEach((button) => {
            button.addEventListener("click", () => {
                setQuantity(input, quantity(input) + Number(button.dataset.step));
            });
        });
        // typing a number by hand
        input.addEventListener("change", () => setQuantity(input, quantity(input)));
    });

    // Restore the quantities when editing an existing order
    update();
});
