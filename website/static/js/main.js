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


  // ── Bulk Import (admin) ──────────────────────────────────────────────────
  const importForm = document.getElementById("importForm");
  if (importForm) {
    const fileInput    = document.getElementById("jsonFile");
    const fileLabel    = document.getElementById("fileLabel");
    const fileLabelEl  = document.querySelector(".import-file-label");
    const importBtn    = document.getElementById("importBtn");
    const progress     = document.getElementById("importProgress");
    const results      = document.getElementById("importResults");
    const schemaToggle = document.getElementById("schemaToggle");
    const schemaBox    = document.getElementById("import-schema");

    // Schema toggle
    if (schemaToggle && schemaBox) {
      schemaToggle.addEventListener("click", (e) => {
        e.preventDefault();
        const hidden = schemaBox.classList.toggle("hidden");
        schemaToggle.textContent = hidden
          ? "Show expected JSON format ▾"
          : "Hide JSON format ▴";
      });
    }

    // File picker label update
    fileInput.addEventListener("change", () => {
      const f = fileInput.files[0];
      if (f) {
        fileLabel.textContent = f.name;
        fileLabelEl.classList.add("has-file");
      } else {
        fileLabel.textContent = "Choose JSON file…";
        fileLabelEl.classList.remove("has-file");
      }
      results.classList.add("hidden");
    });

    // Form submit — AJAX POST with CSRF
    importForm.addEventListener("submit", async (e) => {
      e.preventDefault();
      const file = fileInput.files[0];
      if (!file) return;

      // UI: show spinner, hide old results
      importBtn.disabled = true;
      progress.classList.remove("hidden");
      results.classList.add("hidden");
      results.className = "import-results hidden";

      const fd = new FormData();
      fd.append("json_file", file);
      fd.append("csrf_token", csrfToken);

      try {
        const resp = await fetch("/admin/import_businesses", {
          method: "POST",
          headers: { ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}) },
          body: fd,
        });
        const data = await resp.json();

        progress.classList.add("hidden");
        results.classList.remove("hidden");

        if (!resp.ok) {
          // Hard error from server
          results.classList.add("error");
          results.innerHTML = `<h4>❌ Import Failed</h4><p>${data.error || "Unknown error"}</p>`;
        } else {
          // Determine tone: all good, partial, or all failed
          const tone = data.errors > 0 || data.skipped > 0 ? "partial" : "success";
          results.classList.add(tone);

          let html = `
            <h4>${tone === "success" ? "✅ Import Complete" : "⚠️ Import Finished with Notices"}</h4>
            <div class="import-stat-row">
              <div class="import-stat">
                <span class="import-stat-num">${data.imported}</span>
                <span>imported</span>
              </div>
              <div class="import-stat">
                <span class="import-stat-num">${data.skipped}</span>
                <span>skipped (duplicates)</span>
              </div>
              <div class="import-stat">
                <span class="import-stat-num">${data.errors}</span>
                <span>errors</span>
              </div>
            </div>`;

          if (data.skipped_names && data.skipped_names.length) {
            html += `<p><strong>Skipped (already exist):</strong></p>
              <ul>${data.skipped_names.map(n => `<li>${n}</li>`).join("")}</ul>`;
          }
          if (data.error_details && data.error_details.length) {
            html += `<p style="margin-top:10px"><strong>Errors:</strong></p>
              <ul>${data.error_details.map(e => `<li>${e}</li>`).join("")}</ul>`;
          }
          if (data.imported > 0) {
            html += `<p style="margin-top:12px"><a href="/" style="font-weight:700">→ View imported businesses on the home page</a></p>`;
          }
          results.innerHTML = html;
        }
      } catch (err) {
        progress.classList.add("hidden");
        results.classList.remove("hidden");
        results.classList.add("error");
        results.innerHTML = `<h4>❌ Network Error</h4><p>Could not reach the server. Please try again.</p>`;
      }

      importBtn.disabled = false;
    });
  }

});
