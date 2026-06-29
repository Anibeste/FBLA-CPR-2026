/* ==========================================================================
   MODULE: Onboarding & Interactive Hero Carousel
   ========================================================================== */
document.addEventListener("DOMContentLoaded", () => {
  // Extract contextual root entry container for onboarding elements
  const onboarding = document.querySelector("[data-home-onboarding]");
  if (!onboarding) {
    return;
  }

  // Map sub-panel node structures and control targets[cite: 14]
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
  
  // Carousel slide advancement cadence configuration (4.5 seconds)[cite: 14]
  const AUTO_ADVANCE_MS = 4500;
  
  // Resolve localized schema keys based on current application authorization layout[cite: 14]
  const storageKey = onboarding.dataset.authenticated === "true"
    ? "bizboost-home-tips-state-auth"
    : "bizboost-home-tips-state-guest";
  const defaultState = onboarding.dataset.defaultDismissed === "true"
    ? "dismissed"
    : "visible";
  const searchScrollKey = "bizboost-home-scroll-to-results";

  // Initialize tracking properties[cite: 14]
  let state = defaultState;
  let activeIndex = 0;
  let autoAdvanceTimer = null;
  let hoverPaused = false;

  // Retrieve previous cache state preferences if accessible[cite: 14]
  try {
    const savedState = localStorage.getItem(storageKey);
    if (savedState === "visible" || savedState === "dismissed") {
      state = savedState;
    }
  } catch {
    // Failover silently to default parameters if storage adapters are blocked[cite: 14]
  }

  // Persist visual state changes back to client storage layers[cite: 14]
  function saveState(nextState) {
    state = nextState;
    try {
      localStorage.setItem(storageKey, nextState);
    } catch {
      // Failover to active memory state parameters if storage updates drop[cite: 14]
    }
    syncState();
  }

  // Clear running auto-advance intervals securely[cite: 14]
  function stopAutoAdvance() {
    if (autoAdvanceTimer) {
      window.clearInterval(autoAdvanceTimer);
      autoAdvanceTimer = null;
    }
  }

  // Initialize slide rotation timers under valid state bounds[cite: 14]
  function startAutoAdvance() {
    if (autoAdvanceTimer || hoverPaused || slides.length <= 1) {
      return;
    }

    autoAdvanceTimer = window.setInterval(() => {
      setSlide(activeIndex + 1);
    }, AUTO_ADVANCE_MS);
  }

  // Modulate automatic layout rotation flags[cite: 14]
  function syncAutoAdvance(shouldRun) {
    if (!shouldRun) {
      stopAutoAdvance();
      return;
    }
    startAutoAdvance();
  }

  // Refresh structural accessibility states across indicators[cite: 14]
  function updateDots() {
    if (!dots) {
      return;
    }

    dots.querySelectorAll(".carousel-dot").forEach((dot, index) => {
      dot.classList.toggle("is-active", index === activeIndex);
      dot.setAttribute("aria-current", index === activeIndex ? "true" : "false");
    });
  }

  // Recalculate track translations based on target boundary indices[cite: 14]
  function setSlide(nextIndex) {
    if (!track || !slides.length) {
      return;
    }

    activeIndex = (nextIndex + slides.length) % slides.length;
    track.style.transform = `translateX(-${activeIndex * 100}%)`;
    updateDots();
  }

  // Synchronize responsive screen breakpoints with client visibility states[cite: 14]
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

  // Dynamically generate individual pagination navigation dots[cite: 14]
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

  // Map step actions to pagination control buttons[cite: 14]
  if (prevBtn) {
    prevBtn.addEventListener("click", () => setSlide(activeIndex - 1));
  }

  if (nextBtn) {
    nextBtn.addEventListener("click", () => setSlide(activeIndex + 1));
  }

  // Establish interaction modifiers to prevent skipping actions during pointer interactions[cite: 14]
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

  // Bind actionable interface behaviors directly to status toggles[cite: 14]
  if (hideTipsBtn) {
    hideTipsBtn.addEventListener("click", () => saveState("dismissed"));
  }

  showTipsButtons.forEach((button) => {
    button.addEventListener("click", () => saveState("visible"));
  });

  // Attach conditional change lifecycle hooks across supported window runtimes[cite: 14]
  if (typeof isMobileQuery.addEventListener === "function") {
    isMobileQuery.addEventListener("change", syncState);
  } else if (typeof isMobileQuery.addListener === "function") {
    isMobileQuery.addListener(syncState);
  }

  // Explicitly strip running timers prior to document context unloading[cite: 14]
  window.addEventListener("beforeunload", stopAutoAdvance);

  // Intercept search queries to set positioning flags before redirection updates[cite: 14]
  const searchForm = document.querySelector(".hero-search");
  if (searchForm) {
    searchForm.addEventListener("submit", () => {
      try {
        sessionStorage.setItem(searchScrollKey, "1");
      } catch {
        // Fallback safely if transient sessions are inaccessible[cite: 14]
      }
    });
  }

  // Scroll to listings top when paginating, mirroring search form behavior[cite: 14]
  document.addEventListener("click", (event) => {
    if (!event.target.closest?.("a[data-scroll-to-listings]")) return;
    try {
      sessionStorage.setItem(searchScrollKey, "1");
    } catch {
      // Fallback safely if transient sessions are inaccessible[cite: 14]
    }
  });

  // Evaluate initial structural sizing layout routines[cite: 14]
  syncState();

  // Handle post-query smooth scrolling alignment down to active listings boundaries[cite: 14]
  const resultsSection = document.getElementById("listings-section");
  const shouldScrollToResults = (() => {
    try {
      const stored = sessionStorage.getItem(searchScrollKey);
      if (stored === "1") {
        sessionStorage.removeItem(searchScrollKey);
        return true;
      }
    } catch {
      // Fallback safely to configuration variables if session reads throw errors[cite: 14]
    }
    return resultsSection && resultsSection.dataset.scrollToResults === "true";
  })();

  if (resultsSection && shouldScrollToResults) {
    resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });
  }
});