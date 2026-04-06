// ── BizBoost main.js ────────────────────────────────────────────

document.addEventListener("DOMContentLoaded", () => {
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.content : "";

  // Add CSRF tokens to all POST forms rendered by Jinja.
  document.querySelectorAll('form[method="POST"], form[method="post"]').forEach((form) => {
    if (!csrfToken || form.querySelector('input[name="csrf_token"]')) {
      return;
    }
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = "csrf_token";
    input.value = csrfToken;
    form.appendChild(input);
  });

  // ── Hamburger menu ──────────────────────────────────────────────
  const hamburger = document.getElementById("hamburger");
  const mainNav = document.getElementById("main-nav");

  if (hamburger && mainNav) {
    hamburger.addEventListener("click", () => {
      const expanded = hamburger.getAttribute("aria-expanded") === "true";
      hamburger.setAttribute("aria-expanded", !expanded);
      mainNav.classList.toggle("open");
    });

    // Close on nav link click (mobile)
    mainNav.querySelectorAll("a").forEach((link) => {
      link.addEventListener("click", () => {
        hamburger.setAttribute("aria-expanded", "false");
        mainNav.classList.remove("open");
      });
    });

    // Close on Escape
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && mainNav.classList.contains("open")) {
        hamburger.setAttribute("aria-expanded", "false");
        mainNav.classList.remove("open");
      }
    });
  }

  // ── Flash auto-dismiss ───────────────────────────────────────────
  document.querySelectorAll(".flash-close").forEach((btn) => {
    btn.addEventListener("click", () => {
      const box = btn.closest(".flash");
      box.style.opacity = "0";
      box.style.transition = "opacity .3s";
      setTimeout(() => box.remove(), 300);
    });
  });

  document.querySelectorAll(".flash").forEach((box) => {
    setTimeout(() => {
      if (box && box.parentNode) {
        box.style.transition = "opacity .5s";
        box.style.opacity = "0";
        setTimeout(() => box.remove(), 500);
      }
    }, 5000);
  });

  // ── Favorite toggle (AJAX) ───────────────────────────────────────
  document.querySelectorAll(".fav-form").forEach((form) => {
    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const btn = form.querySelector(".btn-fav, .btn-fav-big");
      try {
        const resp = await fetch(form.action, {
          method: "POST",
          headers: {
            "X-Requested-With": "XMLHttpRequest",
            ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
          },
        });
        const data = await resp.json();
        if (btn.classList.contains("btn-fav")) {
          btn.classList.toggle("favorited", data.favorited);
          btn.textContent = data.favorited ? "❤️ Save" : "🤍 Save";
        } else {
          btn.classList.toggle("favorited", data.favorited);
          btn.textContent = data.favorited ? "❤️ Saved" : "🤍 Save";
        }
      } catch {
        // Fallback to normal form submit on network error
        form.submit();
      }
    });
  });
});
