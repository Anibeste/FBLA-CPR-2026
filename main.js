// ── BizBoost main.js ────────────────────────────────────────────
// Main JavaScript file for BizBoost application UI interactions.
// Handles CSRF protection, navigation, notifications, and user actions.
// Runs after DOM content is loaded to ensure all elements are available.

document.addEventListener("DOMContentLoaded", () => {
  // ── CSRF Token Management ────────────────────────────────────────
  // Extract CSRF token from meta tag for secure AJAX requests.
  // Flask-WTF generates this token server-side for form validation.
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.content : "";

  // Automatically add CSRF tokens to all POST forms rendered by Jinja templates.
  // This ensures server-side validation works for both regular form submissions
  // and AJAX requests without requiring manual token inclusion in templates.
  document.querySelectorAll('form[method="POST"], form[method="post"]').forEach((form) => {
    // Skip if no token available or form already has CSRF input
    if (!csrfToken || form.querySelector('input[name="csrf_token"]')) {
      return;
    }
    // Create hidden input with CSRF token
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = "csrf_token";
    input.value = csrfToken;
    form.appendChild(input);
  });

  // ── Hamburger Menu ──────────────────────────────────────────────
  // Mobile navigation toggle functionality with accessibility features.
  // Provides responsive menu that slides down on mobile devices.
  const hamburger = document.getElementById("hamburger");
  const mainNav = document.getElementById("main-nav");

  if (hamburger && mainNav) {
    // Toggle menu open/closed on hamburger button click
    hamburger.addEventListener("click", () => {
      const expanded = hamburger.getAttribute("aria-expanded") === "true";
      hamburger.setAttribute("aria-expanded", !expanded); // Update ARIA state
      mainNav.classList.toggle("open"); // Toggle CSS class for animation
    });

    // Close menu when navigation links are clicked (mobile UX improvement)
    mainNav.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        hamburger.setAttribute("aria-expanded", "false");
        mainNav.classList.remove("open");
      });
    });

    // Close menu on Escape key press (accessibility and UX)
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && mainNav.classList.contains("open")) {
        hamburger.setAttribute("aria-expanded", "false");
        mainNav.classList.remove("open");
      }
    });
  }

  // ── Flash Message Auto-Dismiss ───────────────────────────────────
  // Handle user-triggered dismissal of flash messages (notifications).
  // Provides smooth fade-out animation before removing from DOM.
  document.querySelectorAll(".flash-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      const box = btn.closest(".flash"); // Find parent flash container
      box.style.opacity = "0"; // Start fade-out
      box.style.transition = "opacity .3s"; // Smooth transition
      setTimeout(() => box.remove(), 300); // Remove after animation completes
    });
  });

  // Auto-dismiss flash messages after 5 seconds for better UX.
  // Messages fade out automatically but can still be manually dismissed.
  document.querySelectorAll(".flash").forEach((box) => {
    setTimeout(() => {
      if (box && box.parentNode) { // Check if element still exists
        box.style.transition = "opacity .5s"; // Slower fade for auto-dismiss
        box.style.opacity = "0";
        setTimeout(() => box.remove(), 500); // Remove after fade completes
      }
    }, 5000); // 5 second delay before auto-dismiss
  });

  // ── Favorite Toggle (AJAX) ───────────────────────────────────────
  // Handle business favorite/unfavorite actions with AJAX for seamless UX.
  // Updates button state without page refresh and provides fallback for errors.
  document.querySelectorAll(".fav-form").forEach((form) => {
    form.addEventListener("submit", async (e) => {
      e.preventDefault(); // Prevent default form submission
      const btn = form.querySelector(".btn-fav, .btn-fav-big"); // Find button element

      try {
        // Send AJAX request to toggle favorite status
        const resp = await fetch(form.action, {
          method: "POST",
          headers: {
            "X-Requested-With": "XMLHttpRequest", // Mark as AJAX request
            ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}), // Include CSRF if available
          },
        });

        const data = await resp.json(); // Parse JSON response

        // Update button appearance and text based on favorite status
        if (btn.classList.contains("btn-fav")) {
          // Small favorite button (used in listings)
          btn.classList.toggle("favorited", data.favorited);
          btn.textContent = data.favorited ? "❤️ Save" : "🤍 Save";
        } else {
          // Large favorite button (used in detail pages)
          btn.classList.toggle("favorited", data.favorited);
          btn.textContent = data.favorited ? "❤️ Saved" : "🤍 Save";
        }
      } catch {
        // Network error or server issue - fallback to regular form submission
        // This ensures functionality works even with JavaScript disabled or network problems
        form.submit();
      }
    });
  });
});
