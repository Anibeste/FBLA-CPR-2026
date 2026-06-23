document.addEventListener("DOMContentLoaded", () => {
  const onboarding = document.querySelector("[data-home-onboarding]");
  if (!onboarding) {
    return;
  }

  const tipsPanel = onboarding.querySelector(".hero-guide");
  const carouselPanel = onboarding.querySelector(".hero-carousel");
  const hideTipsBtn = onboarding.querySelector("[data-hide-home-tips]");
  const showTipsButtons = Array.from(
    document.querySelectorAll("[data-show-home-tips]"),
  );
  const track = onboarding.querySelector("[data-carousel-track]");
  const dots = onboarding.querySelector("[data-carousel-dots]");
  const prevBtn = onboarding.querySelector("[data-carousel-prev]");
  const nextBtn = onboarding.querySelector("[data-carousel-next]");
  const slides = Array.from(onboarding.querySelectorAll(".carousel-slide"));
  const isMobileQuery = window.matchMedia("(max-width: 768px)");
  const AUTO_ADVANCE_MS = 4500;
  const storageKey = onboarding.dataset.authenticated === "true"
    ? "bizboost-home-tips-state-auth"
    : "bizboost-home-tips-state-guest";
  const defaultState = onboarding.dataset.defaultDismissed === "true"
    ? "dismissed"
    : "visible";
  const searchScrollKey = "bizboost-home-scroll-to-results";

  let state = defaultState;
  let activeIndex = 0;
  let autoAdvanceTimer = null;
  let hoverPaused = false;

  try {
    const savedState = localStorage.getItem(storageKey);
    if (savedState === "visible" || savedState === "dismissed") {
      state = savedState;
    }
  } catch {
    // If storage is unavailable, fall back to the default state.
  }

  function saveState(nextState) {
    state = nextState;
    try {
      localStorage.setItem(storageKey, nextState);
    } catch {
      // Ignore storage failures and keep the in-memory preference.
    }
    syncState();
  }

  function stopAutoAdvance() {
    if (autoAdvanceTimer) {
      window.clearInterval(autoAdvanceTimer);
      autoAdvanceTimer = null;
    }
  }

  function startAutoAdvance() {
    if (autoAdvanceTimer || hoverPaused || slides.length <= 1) {
      return;
    }

    autoAdvanceTimer = window.setInterval(() => {
      setSlide(activeIndex + 1);
    }, AUTO_ADVANCE_MS);
  }

  function syncAutoAdvance(shouldRun) {
    if (!shouldRun) {
      stopAutoAdvance();
      return;
    }
    startAutoAdvance();
  }

  function updateDots() {
    if (!dots) {
      return;
    }

    dots.querySelectorAll(".carousel-dot").forEach((dot, index) => {
      dot.classList.toggle("is-active", index === activeIndex);
      dot.setAttribute("aria-current", index === activeIndex ? "true" : "false");
    });
  }

  function setSlide(nextIndex) {
    if (!track || !slides.length) {
      return;
    }

    activeIndex = (nextIndex + slides.length) % slides.length;
    track.style.transform = `translateX(-${activeIndex * 100}%)`;
    updateDots();
  }

  function syncState() {
    const isMobile = isMobileQuery.matches;
    const tipsDismissed = state === "dismissed";
    const showCarousel = tipsDismissed && !isMobile && slides.length > 0;

    tipsPanel.hidden = tipsDismissed;
    carouselPanel.hidden = !showCarousel;
    onboarding.classList.toggle("is-collapsed", tipsDismissed && isMobile);

    showTipsButtons.forEach((button) => {
      button.hidden = !tipsDismissed;
    });

    if (!tipsDismissed) {
      setSlide(0);
    }

    syncAutoAdvance(showCarousel);
  }

  if (dots && slides.length > 1) {
    slides.forEach((_, index) => {
      const dot = document.createElement("button");
      dot.type = "button";
      dot.className = "carousel-dot";
      dot.setAttribute("aria-label", `Show carousel image ${index + 1}`);
      dot.addEventListener("click", () => setSlide(index));
      dots.appendChild(dot);
    });
  }

  if (prevBtn) {
    prevBtn.addEventListener("click", () => setSlide(activeIndex - 1));
  }

  if (nextBtn) {
    nextBtn.addEventListener("click", () => setSlide(activeIndex + 1));
  }

  if (carouselPanel) {
    carouselPanel.addEventListener("mouseenter", () => {
      hoverPaused = true;
      stopAutoAdvance();
    });

    carouselPanel.addEventListener("mouseleave", () => {
      hoverPaused = false;
      startAutoAdvance();
    });
  }

  if (hideTipsBtn) {
    hideTipsBtn.addEventListener("click", () => saveState("dismissed"));
  }

  showTipsButtons.forEach((button) => {
    button.addEventListener("click", () => saveState("visible"));
  });

  if (typeof isMobileQuery.addEventListener === "function") {
    isMobileQuery.addEventListener("change", syncState);
  } else if (typeof isMobileQuery.addListener === "function") {
    isMobileQuery.addListener(syncState);
  }

  window.addEventListener("beforeunload", stopAutoAdvance);

  const searchForm = document.querySelector(".hero-search");
  if (searchForm) {
    searchForm.addEventListener("submit", () => {
      try {
        sessionStorage.setItem(searchScrollKey, "1");
      } catch {
        // Ignore storage failures; the fallback dataset flag still handles
        // the common cases.
      }
    });
  }

  syncState();

  const resultsSection = document.getElementById("listings-section");
  const shouldScrollToResults = (() => {
    try {
      const stored = sessionStorage.getItem(searchScrollKey);
      if (stored === "1") {
        sessionStorage.removeItem(searchScrollKey);
        return true;
      }
    } catch {
      // Ignore storage failures and fall back to the page state.
    }
    return resultsSection && resultsSection.dataset.scrollToResults === "true";
  })();

  if (resultsSection && shouldScrollToResults) {
    resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
  }

});
