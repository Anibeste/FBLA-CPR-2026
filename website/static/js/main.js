// ── BizBoost main.js ────────────────────────────────────────────

document.addEventListener("DOMContentLoaded", () => {
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.content : "";
  const scrollRestoreKey = "bizboost:scroll-restore";
  const confirmDialog = document.getElementById("confirm-dialog");
  const confirmTitle = confirmDialog
    ? confirmDialog.querySelector("#confirm-dialog-title")
    : null;
  const confirmMessage = confirmDialog
    ? confirmDialog.querySelector("#confirm-dialog-message")
    : null;
  const confirmOk = confirmDialog
    ? confirmDialog.querySelector("[data-confirm-ok]")
    : null;
  const confirmCancel = confirmDialog
    ? confirmDialog.querySelector("[data-confirm-cancel]")
    : null;
  let pendingConfirmForm = null;
  let pendingConfirmSubmitter = null;
  let returnFocusEl = null;

  const closeConfirmDialog = () => {
    if (!confirmDialog) return;
    pendingConfirmForm = null;
    pendingConfirmSubmitter = null;
    confirmDialog.hidden = true;
    confirmDialog.classList.remove("is-open");
    confirmDialog.setAttribute("aria-hidden", "true");
    if (returnFocusEl && typeof returnFocusEl.focus === "function") {
      returnFocusEl.focus();
    }
    returnFocusEl = null;
  };

  const openConfirmDialog = (form, submitter) => {
    if (!confirmDialog || !confirmTitle || !confirmMessage || !confirmOk) {
      return false;
    }

    const title = form.dataset.confirmTitle || "Please confirm";
    const message = form.dataset.confirmMessage || title;
    const okText = form.dataset.confirmOkText || "Continue";

    confirmTitle.textContent = title;
    confirmMessage.textContent = message;
    confirmOk.textContent = okText;

    pendingConfirmForm = form;
    pendingConfirmSubmitter = submitter || null;
    returnFocusEl = submitter || document.activeElement;

    confirmDialog.hidden = false;
    confirmDialog.classList.add("is-open");
    confirmDialog.setAttribute("aria-hidden", "false");

    confirmCancel && confirmCancel.focus();
    return true;
  };

  if (confirmDialog) {
    confirmDialog.addEventListener("click", (event) => {
      if (event.target === confirmDialog || event.target === confirmCancel) {
        closeConfirmDialog();
      }
    });

    confirmDialog.addEventListener("keydown", (event) => {
      if (event.key === "Escape") {
        event.preventDefault();
        closeConfirmDialog();
      }
    });

    confirmOk.addEventListener("click", () => {
      if (!pendingConfirmForm) return;

      const form = pendingConfirmForm;
      const submitter = pendingConfirmSubmitter;
      form.dataset.confirmed = "true";
      closeConfirmDialog();

      try {
        if (submitter && typeof form.requestSubmit === "function") {
          form.requestSubmit(submitter);
        } else if (typeof form.requestSubmit === "function") {
          form.requestSubmit();
        } else {
          form.submit();
        }
      } finally {
        window.setTimeout(() => {
          delete form.dataset.confirmed;
        }, 0);
      }
    });

    confirmCancel.addEventListener("click", (event) => {
      event.preventDefault();
      closeConfirmDialog();
    });
  }

  const restoreScrollPosition = () => {
    const raw = sessionStorage.getItem(scrollRestoreKey);
    if (!raw) return;

    sessionStorage.removeItem(scrollRestoreKey);

    try {
      const { y, ts } = JSON.parse(raw);
      if (typeof y !== "number") return;
      if (typeof ts === "number" && Date.now() - ts > 10000) return;

      window.requestAnimationFrame(() => {
        window.requestAnimationFrame(() => {
          window.scrollTo({ top: y, behavior: "auto" });
        });
      });
    } catch {
      sessionStorage.removeItem(scrollRestoreKey);
    }
  };

  restoreScrollPosition();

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

  // ── Scrollbar interaction sizing ───────────────────────────────
  const scrollbarInteractionClass = "scrollbar-interacting";
  const scrollbarInteractionHitSize = 12;
  const rootElement = document.documentElement;
  let scrollbarInteractionActive = false;
  let scrollbarInteractionTicking = false;

  const updateScrollbarInteractionState = (event) => {
    const hasVerticalScrollbar = rootElement.scrollHeight > window.innerHeight + 1;
    const hasHorizontalScrollbar = rootElement.scrollWidth > window.innerWidth + 1;
    const nearVerticalScrollbar =
      hasVerticalScrollbar && event.clientX >= window.innerWidth - scrollbarInteractionHitSize;
    const nearHorizontalScrollbar =
      hasHorizontalScrollbar && event.clientY >= window.innerHeight - scrollbarInteractionHitSize;

    scrollbarInteractionActive = nearVerticalScrollbar || nearHorizontalScrollbar;
    rootElement.classList.toggle(scrollbarInteractionClass, scrollbarInteractionActive);
  };

  const scheduleScrollbarInteractionUpdate = (event) => {
    if (scrollbarInteractionTicking) return;
    scrollbarInteractionTicking = true;

    window.requestAnimationFrame(() => {
      updateScrollbarInteractionState(event);
      scrollbarInteractionTicking = false;
    });
  };

  window.addEventListener("pointermove", (event) => {
    scheduleScrollbarInteractionUpdate(event);
  }, { passive: true });

  window.addEventListener("pointerleave", () => {
    scrollbarInteractionActive = false;
    rootElement.classList.remove(scrollbarInteractionClass);
  });

  window.addEventListener("blur", () => {
    scrollbarInteractionActive = false;
    rootElement.classList.remove(scrollbarInteractionClass);
  });

  // ── Hamburger menu ──────────────────────────────────────────────
  const hamburger = document.getElementById("hamburger");
  const mainNav = document.getElementById("main-nav");
  const siteHeader = document.querySelector(".site-header");
  const mainContent = document.querySelector("main");

  if (hamburger && mainNav) {
    hamburger.addEventListener("click", () => {
      const expanded = hamburger.getAttribute("aria-expanded") === "true";
      hamburger.setAttribute("aria-expanded", !expanded);
      mainNav.classList.toggle("open");
      if (siteHeader) {
        siteHeader.classList.remove("site-header--hidden");
      }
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

  // Hide header on scroll down and show on scroll up
  if (siteHeader) {
    let lastScrollY = window.scrollY;
    let ticking = false;
    let hideThreshold = 0;

    const refreshHideThreshold = () => {
      if (mainContent) {
        hideThreshold = Math.max(0, mainContent.offsetTop - 8);
      } else {
        hideThreshold = Math.max(0, siteHeader.offsetHeight - 8);
      }
    };

    refreshHideThreshold();
    window.addEventListener("resize", refreshHideThreshold);

    const updateHeaderVisibility = () => {
      const currentY = window.scrollY;
      const scrollingDown = currentY > lastScrollY;
      const menuOpen = !!mainNav && mainNav.classList.contains("open");

      if (menuOpen || currentY <= hideThreshold || !scrollingDown) {
        siteHeader.classList.remove("site-header--hidden");
      } else {
        siteHeader.classList.add("site-header--hidden");
      }

      lastScrollY = currentY;
      ticking = false;
    };

    window.addEventListener("scroll", () => {
      if (!ticking) {
        window.requestAnimationFrame(updateHeaderVisibility);
        ticking = true;
      }
    }, { passive: true });
  }

  // ── Native-styled confirmation modal ────────────────────────────
  document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!(form instanceof HTMLFormElement)) return;
    if (!form.hasAttribute("data-confirm") || form.dataset.confirmed === "true") return;

    event.preventDefault();
    if (openConfirmDialog(form, event.submitter || null)) {
      return;
    }
  });

  // ── Pagination scroll restore ────────────────────────────────────
  document.addEventListener("click", (event) => {
    const link = event.target.closest?.("a[data-preserve-scroll]");
    if (!link) return;
    sessionStorage.setItem(
      scrollRestoreKey,
      JSON.stringify({ y: window.scrollY, ts: Date.now() })
    );
  });

  // ── Admin client-side pagination ─────────────────────────────────
  document.querySelectorAll("[data-admin-pagination]").forEach((root) => {
    const items = Array.from(root.querySelectorAll("[data-admin-pagination-item]"));
    const info = root.querySelector("[data-admin-pagination-info]");
    const prevBtn = root.querySelector("[data-admin-pagination-prev]");
    const nextBtn = root.querySelector("[data-admin-pagination-next]");
    const pageButtons = Array.from(root.querySelectorAll("[data-admin-pagination-page]"));
    const pageSize = Number(root.dataset.pageSize || "0") || 10;

    if (!items.length) return;

    const totalItems = items.length;
    const totalPages = Math.max(1, Math.ceil(totalItems / pageSize));
    let currentPage = 1;

    const renderPage = (page) => {
      currentPage = Math.min(Math.max(1, page), totalPages);
      const start = (currentPage - 1) * pageSize;
      const end = Math.min(start + pageSize, totalItems);

      items.forEach((item, index) => {
        const itemPage = Math.floor(index / pageSize) + 1;
        item.hidden = itemPage !== currentPage;
      });

      if (info) {
        info.textContent = `${totalItems === 0 ? 0 : start + 1}-${end}`;
      }

      if (prevBtn) {
        prevBtn.disabled = currentPage === 1;
      }
      if (nextBtn) {
        nextBtn.disabled = currentPage === totalPages;
      }

      pageButtons.forEach((button) => {
        const buttonPage = Number(button.dataset.adminPaginationPage || "0");
        const isActive = buttonPage === currentPage;
        button.classList.toggle("active", isActive);
        button.disabled = isActive;
        button.setAttribute("aria-current", isActive ? "page" : "false");
      });
    };

    prevBtn && prevBtn.addEventListener("click", () => renderPage(currentPage - 1));
    nextBtn && nextBtn.addEventListener("click", () => renderPage(currentPage + 1));
    pageButtons.forEach((button) => {
      button.addEventListener("click", () => {
        renderPage(Number(button.dataset.adminPaginationPage || "1"));
      });
    });

    renderPage(1);
  });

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
          btn.innerHTML = `<i data-lucide="heart" class="icon${data.favorited ? " icon-heart-filled" : ""}" aria-hidden="true"></i> ${data.favorited ? "Saved" : "Save"}`;
        } else {
          btn.classList.toggle("favorited", data.favorited);
          btn.innerHTML = `<i data-lucide="heart" class="icon${data.favorited ? " icon-heart-filled" : ""}" aria-hidden="true"></i> ${data.favorited ? "Saved" : "Save"}`;
        }
        if (window.lucide) lucide.createIcons();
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
          results.innerHTML = `<h4>Import Failed</h4><p>${data.error || "Unknown error"}</p>`;
        } else {
          // Determine tone: all good, partial, or all failed
          const tone = data.errors > 0 || data.skipped > 0 ? "partial" : "success";
          results.classList.add(tone);

          let html = `
            <h4>${tone === "success" ? "Import Complete" : "Import Finished with Notices"}</h4>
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
        results.innerHTML = `<h4>Network Error</h4><p>Could not reach the server. Please try again.</p>`;
      }

      importBtn.disabled = false;
    });
  }

  // ── Auto-growing textareas ───────────────────────────────────────
  // Any textarea[data-autogrow] expands to fit its content as the user types
  // (and wraps), so long entries never hide behind a scrollbar.
  document.querySelectorAll("textarea[data-autogrow]").forEach((textarea) => {
    const grow = () => {
      textarea.style.height = "auto";
      textarea.style.height = `${textarea.scrollHeight}px`;
    };
    textarea.addEventListener("input", grow);
    // Defer once so the initial measurement uses the rendered layout.
    window.requestAnimationFrame(grow);
  });

  // ── Character-count trackers ─────────────────────────────────────
  // Pairs a field[data-char-count] with a [data-char-current] span in the same
  // .form-group, surfacing how close the user is to the maxlength limit.
  document
    .querySelectorAll("[data-char-count]")
    .forEach((field) => {
      const counter = field
        .closest(".form-group")
        ?.querySelector("[data-char-current]");
      if (!counter) return;
      const update = () => {
        counter.textContent = field.value.length;
      };
      field.addEventListener("input", update);
      update();
    });

});
