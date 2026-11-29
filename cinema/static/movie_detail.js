// Cinema Paradiso movie detail page.
// Manual stills carousel and poster-to-YouTube trailer switch.
// No automatic movement or third-party JS library is required.

document.addEventListener("DOMContentLoaded", () => {
    const carousel = document.querySelector("[data-movie-carousel]");
    if (carousel) {
        const slides = [...carousel.querySelectorAll("[data-movie-slide]")];
        const dots = [...carousel.querySelectorAll("[data-movie-dot]")];
        let current = 0;

        function show(index) {
            if (!slides.length) return;
            current = (index + slides.length) % slides.length;

            slides.forEach((slide, i) => {
                slide.hidden = i !== current;
                slide.classList.toggle("is-active", i === current);
            });

            dots.forEach((dot, i) => {
                const selected = i === current;
                dot.classList.toggle("is-active", selected);
                dot.setAttribute("aria-pressed", String(selected));
            });
        }

        carousel.querySelector("[data-movie-prev]")?.addEventListener("click", () => {
            show(current - 1);
        });
        carousel.querySelector("[data-movie-next]")?.addEventListener("click", () => {
            show(current + 1);
        });
        dots.forEach((dot, i) => dot.addEventListener("click", () => show(i)));
        show(0);
    }

    const poster = document.querySelector(".movie-poster-trailer[data-youtube-id]");
    if (!poster) return;

    const videoId = poster.dataset.youtubeId || "";
    if (!/^[a-zA-Z0-9_-]{11}$/.test(videoId)) return;

    const detail = poster.closest("[data-movie-detail]");
    const posterButton = poster.querySelector("[data-movie-trailer-open]");
    const player = poster.querySelector("[data-movie-trailer-player]");
    const videoContainer = poster.querySelector("[data-movie-trailer-video]");
    const closeButton = poster.querySelector("[data-movie-trailer-close]");
    if (!detail || !posterButton || !player || !videoContainer || !closeButton) return;

    posterButton.addEventListener("click", () => {
        const iframe = document.createElement("iframe");
        iframe.src = `https://www.youtube-nocookie.com/embed/${videoId}?autoplay=1&rel=0`;
        iframe.title = "Movie trailer";
        iframe.allow = "accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share";
        iframe.referrerPolicy = "strict-origin-when-cross-origin";
        iframe.allowFullscreen = true;

        videoContainer.replaceChildren(iframe);
        posterButton.hidden = true;
        player.hidden = false;
        detail.classList.add("is-trailer-playing");
        closeButton.focus();
    });

    function closeTrailer() {
        // Removing the iframe stops YouTube playback immediately.
        videoContainer.replaceChildren();
        player.hidden = true;
        posterButton.hidden = false;
        detail.classList.remove("is-trailer-playing");
        posterButton.focus();
    }

    closeButton.addEventListener("click", closeTrailer);
    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape" && !player.hidden) closeTrailer();
    });
});
