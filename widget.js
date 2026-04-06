/**
 * BizBoost AI Widget — widget.js
 *
 * Provides two intelligent features rendered as a floating panel:
 *   1. Q&A Chat  — multi-turn conversation with the Groq-backed assistant
 *                  (/api/ai_chat).  Full conversation history is sent on
 *                  every request so the model has context.
 *   2. For You   — personalised business recommendations fetched from
 *                  /api/recommendations (login required).
 *
 * The widget is self-contained: it injects its own markup and styles so
 * it works on any page that includes this script tag.
 *
 * Data structures used:
 *   conversationHistory — Array<{role: string, content: string}>
 *     Maintains the ordered chat turns sent to the backend.  Using an
 *     array (list) here is the natural choice because message order must
 *     be preserved and we append O(1) at the end.
 */

// ── Self-executing anonymous function ─────────────────────────────────────
// Wraps everything in IIFE to avoid polluting global namespace and ensure
// strict mode compliance. This prevents variable conflicts with other scripts.
(function () {
  "use strict";

  // ── Helper Functions ─────────────────────────────────────────────────────

  /**
   * Create a DOM element with optional class and innerHTML.
   * Utility function to reduce boilerplate when building DOM elements.
   * @param {string} tag - HTML tag name (e.g., 'div', 'button')
   * @param {string} [cls] - CSS class name(s)
   * @param {string} [html] - Inner HTML content
   * @returns {HTMLElement} The created DOM element
   */
  function el(tag, cls, html) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html !== undefined) e.innerHTML = html;
    return e;
  }

  // ── Widget Markup Construction ───────────────────────────────────────────
  // Build the complete widget HTML structure as a string for injection.
  // This approach keeps the markup organized and allows for easy maintenance.
  // The widget includes tabs for chat and recommendations, with proper ARIA attributes.

  const wrapper = el("div", "ai-widget-wrapper");
  wrapper.innerHTML = `
    <button id="ai-widget-toggle" class="ai-toggle" aria-label="Open AI assistant" aria-expanded="false">💬</button>
    <div id="ai-widget-panel" class="ai-panel" hidden aria-label="AI assistant panel" role="dialog">

      <!-- Tab bar with accessibility attributes -->
      <div class="ai-tabs" role="tablist">
        <button class="ai-tab ai-tab--active" data-tab="chat" role="tab" aria-selected="true"  aria-controls="tab-chat">💬 Ask AI</button>
        <button class="ai-tab"               data-tab="recs" role="tab" aria-selected="false" aria-controls="tab-recs">✨ For You</button>
        <button id="ai-widget-close" class="ai-close" aria-label="Close assistant">✕</button>
      </div>

      <!-- Chat tab with message history and input form -->
      <div id="tab-chat" class="ai-tab-panel" role="tabpanel">
        <div id="ai-messages" class="ai-messages" aria-live="polite" aria-atomic="false"></div>
        <form id="ai-form" class="ai-form">
          <input id="ai-input" type="text" placeholder="Ask about businesses, deals, how to review…"
                 autocomplete="off" aria-label="Ask a question" required />
          <button type="submit" class="ai-send" aria-label="Send">↑</button>
        </form>
      </div>

      <!-- Recommendations tab with loading placeholder -->
      <div id="tab-recs" class="ai-tab-panel" hidden role="tabpanel">
        <div id="recs-list" class="recs-list" aria-live="polite">
          <p class="recs-placeholder">Loading personalised picks…</p>
        </div>
      </div>

    </div>
  `;
  document.body.appendChild(wrapper);

  // ── CSRF Token Extraction ────────────────────────────────────────────────
  // Extract CSRF token from meta tag for secure API requests.
  // This token is generated server-side and used for request validation.
  const csrfMeta = document.querySelector('meta[name="csrf-token"]');
  const csrfToken = csrfMeta ? csrfMeta.content : "";

  // ── Widget Styles Injection ──────────────────────────────────────────────
  // Inject comprehensive CSS styles directly into the document head.
  // This ensures the widget is completely self-contained and styled consistently
  // across all pages without requiring external stylesheet dependencies.

  const style = el("style");
  style.textContent = `
    /* Widget container - fixed positioning for floating behavior */
    .ai-widget-wrapper { position:fixed; right:20px; bottom:20px; z-index:1200; font-family:'DM Sans',sans-serif; }

    /* Toggle button - circular design with hover animations */
    .ai-toggle {
      width:56px; height:56px; border-radius:28px; border:none;
      background:#f59e0b; color:#0f1b2d; font-size:22px;
      box-shadow:0 6px 20px rgba(245,158,11,.35); cursor:pointer;
      transition:transform .15s, box-shadow .15s;
    }
    .ai-toggle:hover { transform:scale(1.08); box-shadow:0 8px 28px rgba(245,158,11,.45); }

    /* Main panel - positioned above toggle button with shadow */
    .ai-panel {
      position:absolute; bottom:68px; right:0;
      width:340px; height:460px;
      background:#fff; border-radius:14px;
      box-shadow:0 16px 48px rgba(15,27,45,.22);
      display:flex; flex-direction:column; overflow:hidden;
    }
    .ai-panel[hidden] { display:none; }

    /* Tab navigation bar with dark theme */
    .ai-tabs {
      display:flex; align-items:center; gap:4px;
      background:#0f1b2d; padding:8px 10px;
    }
    .ai-tab {
      flex:1; padding:7px 10px; border:none; border-radius:8px;
      background:transparent; color:rgba(255,255,255,.6);
      font-size:.8rem; font-weight:600; cursor:pointer;
      transition:background .15s, color .15s;
    }
    .ai-tab--active { background:rgba(255,255,255,.12); color:#f59e0b; }
    .ai-close {
      background:none; border:none; color:rgba(255,255,255,.5);
      font-size:1rem; cursor:pointer; padding:4px 8px; margin-left:auto;
    }
    .ai-close:hover { color:#fff; }

    /* Tab panels - flex layout for proper content flow */
    .ai-tab-panel { display:flex; flex-direction:column; flex:1; overflow:hidden; }
    .ai-tab-panel[hidden] { display:none; }

    /* Messages container - scrollable chat history */
    .ai-messages {
      flex:1; overflow-y:auto; padding:12px;
      display:flex; flex-direction:column; gap:8px;
    }
    .ai-msg {
      padding:9px 12px; border-radius:10px;
      max-width:88%; font-size:.85rem; line-height:1.45; word-break:break-word;
    }
    .ai-msg.user      { align-self:flex-end; background:#0f1b2d; color:#fff; }
    .ai-msg.assistant { align-self:flex-start; background:#f1f5f9; color:#1e293b; }
    .ai-msg.typing    { opacity:.6; font-style:italic; }

    /* Chat input form - positioned at bottom with send button */
    .ai-form { display:flex; border-top:1px solid #e2e8f0; padding:8px; gap:6px; }
    .ai-form input {
      flex:1; padding:8px 12px; border:1.5px solid #e2e8f0; border-radius:8px;
      font-size:.85rem; outline:none;
    }
    .ai-form input:focus { border-color:#f59e0b; }
    .ai-send {
      background:#f59e0b; color:#0f1b2d; border:none;
      border-radius:8px; padding:8px 12px; font-size:1rem;
      font-weight:700; cursor:pointer;
    }

    /* Recommendations list - scrollable with card layout */
    .recs-list { flex:1; overflow-y:auto; padding:12px; display:flex; flex-direction:column; gap:10px; }
    .recs-placeholder { color:#94a3b8; font-size:.85rem; text-align:center; margin-top:20px; }
    .rec-card {
      display:flex; align-items:center; gap:10px;
      padding:10px; border-radius:10px; border:1px solid #e2e8f0;
      text-decoration:none; color:inherit; transition:background .15s;
    }
    .rec-card:hover { background:#f8fafc; }
    .rec-logo {
      width:40px; height:40px; border-radius:8px; overflow:hidden;
      background:#0f1b2d; display:flex; align-items:center;
      justify-content:center; font-size:1.2rem; flex-shrink:0;
    }
    .rec-logo img { width:100%; height:100%; object-fit:cover; }
    .rec-info { flex:1; min-width:0; }
    .rec-name { font-weight:700; font-size:.85rem; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .rec-meta { font-size:.75rem; color:#64748b; }
    .rec-stars { color:#f59e0b; }
    .rec-empty { color:#94a3b8; font-size:.85rem; text-align:center; padding:20px; }
  `;
  document.head.appendChild(style);

  // ── State Management ─────────────────────────────────────────────────────

  /**
   * conversationHistory stores all message turns sent to the AI so the
   * backend can provide contextually relevant follow-up answers.
   * Each element: { role: "user"|"assistant", content: string }
   * Array chosen: ordered, append O(1), easy slice for context window.
   * @type {Array<{role: string, content: string}>}
   */
  const conversationHistory = [];

  // ── DOM Element References ───────────────────────────────────────────────
  // Cache frequently used DOM elements for performance and cleaner code.
  // These references are established once during initialization.

  const toggleBtn = document.getElementById("ai-widget-toggle");
  const panel = document.getElementById("ai-widget-panel");
  const closeBtn = document.getElementById("ai-widget-close");
  const messages = document.getElementById("ai-messages");
  const form = document.getElementById("ai-form");
  const input = document.getElementById("ai-input");
  const recsList = document.getElementById("recs-list");
  const tabBtns = document.querySelectorAll(".ai-tab[data-tab]");
  const tabPanels = {
    chat: document.getElementById("tab-chat"),
    recs: document.getElementById("tab-recs"),
  };

  // ── Intro Message Management ─────────────────────────────────────────────
  // Track whether the welcome message has been shown in this session.
  // Prevents showing the intro multiple times if the widget is opened/closed.
  let introShownThisLoad = false;

  /**
   * Display the introductory welcome message when the chat is first opened.
   * This helps users understand what the AI assistant can do.
   */
  function showIntroMessage() {
    if (introShownThisLoad) {
      return; // Only show once per page load
    }

    appendMessage(
      "Hi, I’m BizBoost Assistant. I can help you find businesses, explain how the site works, and point you to reviews, deals, favorites, and recommendations.",
      "assistant",
    );
    introShownThisLoad = true;
  }

  // ── Panel Visibility Controls ────────────────────────────────────────────
  // Handle opening/closing the widget panel with proper accessibility support.

  // Toggle panel visibility when clicking the main button
  toggleBtn.addEventListener("click", () => {
    const willOpen = panel.hidden; // Check current state
    panel.hidden = !panel.hidden; // Toggle visibility
    toggleBtn.setAttribute("aria-expanded", String(willOpen)); // Update ARIA state
    if (willOpen) {
      showIntroMessage(); // Show welcome message on first open
      input.focus(); // Focus input for immediate typing
    }
  });

  // Close panel when clicking the X button
  closeBtn.addEventListener("click", () => {
    panel.hidden = true;
    toggleBtn.setAttribute("aria-expanded", "false");
  });

  // Keyboard accessibility — close on Escape key
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !panel.hidden) {
      panel.hidden = true;
      toggleBtn.setAttribute("aria-expanded", "false");
      toggleBtn.focus(); // Return focus to toggle button
    }
  });

  // ── Tab Switching Logic ──────────────────────────────────────────────────
  // Handle switching between Chat and Recommendations tabs.
  // Updates ARIA attributes for accessibility and loads content as needed.

  tabBtns.forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab; // Get target tab identifier

      // Update tab button states and ARIA attributes
      tabBtns.forEach((b) => {
        const isActive = b.dataset.tab === target;
        b.classList.toggle("ai-tab--active", isActive);
        b.setAttribute("aria-selected", String(isActive));
      });

      // Show/hide tab panels
      Object.entries(tabPanels).forEach(([key, pnl]) => {
        pnl.hidden = key !== target;
      });

      // Load recommendations when switching to that tab
      if (target === "recs") loadRecommendations();
    });
  });

  // ── Chat Functionality ───────────────────────────────────────────────────

  /**
   * Append a message bubble to the chat container.
   * Automatically scrolls to show the new message.
   * @param {string} text - Bubble text content
   * @param {string} cls  - CSS class: "user" | "assistant" | "typing"
   * @returns {HTMLElement} The created message element
   */
  function appendMessage(text, cls) {
    const m = el("div", "ai-msg " + cls);
    m.textContent = text;
    messages.appendChild(m);
    messages.scrollTop = messages.scrollHeight; // Auto-scroll to bottom
    return m;
  }

  /**
   * POST the latest user prompt to /api/ai_chat and stream the plain-text
   * reply into the provided bubble element for real-time display.
   * @param {HTMLElement} bubble - Assistant bubble to update live with streaming response
   * @returns {Promise<string|null>} Full reply text, or null on error
   */
  async function streamReply(bubble) {
    try {
      // Send conversation history to maintain context
      const res = await fetch("/api/ai_chat", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
        },
        body: JSON.stringify({
          prompt: conversationHistory[conversationHistory.length - 1].content,
        }),
      });

      if (!res.ok) {
        // Handle API errors gracefully with user-friendly messages
        let errText = "Upstream error";
        try {
          const j = await res.json();
          errText = j.details || j.error || errText;
        } catch {}
        bubble.textContent = errText;
        bubble.classList.remove("typing");
        return null;
      }

      // Stream response chunks for real-time display
      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let reply = "";
      let done = false;

      while (!done) {
        const { value, done: d } = await reader.read();
        done = d;
        if (value) {
          reply += decoder.decode(value, { stream: true });
          bubble.textContent = reply;
          messages.scrollTop = messages.scrollHeight; // Keep scrolled to bottom
        }
      }

      bubble.classList.remove("typing"); // Remove typing indicator
      return reply;

    } catch {
      // Handle network errors with fallback message
      bubble.textContent = "Network error — please try again.";
      bubble.classList.remove("typing");
      return null;
    }
  }

  // ── Chat Form Submission ─────────────────────────────────────────────────
  // Handle user input submission and coordinate the chat flow.

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const prompt = input.value.trim();
    if (!prompt) return; // Ignore empty submissions

    input.value = ""; // Clear input immediately
    input.disabled = true; // Prevent multiple submissions

    // Add user message to conversation history and display it
    conversationHistory.push({ role: "user", content: prompt });
    appendMessage(prompt, "user");

    // Show typing indicator while waiting for response
    const bubble = appendMessage("Thinking…", "assistant typing");
    const reply = await streamReply(bubble);

    // Store assistant response for future context
    if (reply) conversationHistory.push({ role: "assistant", content: reply });

    input.disabled = false; // Re-enable input
    input.focus(); // Return focus for continued conversation
  });

  // ── Recommendations System ───────────────────────────────────────────────
  // Handle loading and displaying personalized business recommendations.

  /** Guard: load only once per widget session to avoid duplicate requests. */
  let recsLoaded = false;

  /**
   * Fetch personalised recommendations from /api/recommendations and render
   * clickable business cards. Handles authentication gracefully.
   * Only loads once per session to avoid unnecessary API calls.
   */
  async function loadRecommendations() {
    if (recsLoaded) return; // Prevent duplicate loads
    recsLoaded = true;

    // Show loading state
    recsList.innerHTML = `<p class="recs-placeholder">Loading your picks…</p>`;

    try {
      const res = await fetch("/api/recommendations");

      // Handle unauthenticated users gracefully
      if (res.status === 401) {
        recsList.innerHTML = `<p class="rec-empty">Log in to see personalised recommendations.</p>`;
        return;
      }

      if (!res.ok) throw new Error("Server error");

      const { businesses: bizList = [] } = await res.json();

      // Handle case where user has no recommendations yet
      if (!bizList.length) {
        recsList.innerHTML = `<p class="rec-empty">Browse and review businesses to get personalised picks!</p>`;
        return;
      }

      // Clear loading state and render business cards
      recsList.innerHTML = "";
      bizList.forEach((biz) => {
        const card = el("a", "rec-card");
        card.href = `/business/${biz.id}`;
        card.title = biz.name;

        // Business logo with fallback
        const logoDiv = el("div", "rec-logo");
        if (biz.logo_url) {
          const img = document.createElement("img");
          img.src = `/uploads/${biz.logo_url}`;
          img.alt = biz.name;
          logoDiv.appendChild(img);
        } else {
          logoDiv.textContent = "🏪"; // Generic business icon
        }

        // Build star rating display from numeric rating
        const filled = Math.round(biz.avg_rating);
        const stars = "★".repeat(filled) + "☆".repeat(5 - filled);

        // Business information section
        const info = el("div", "rec-info");
        info.innerHTML = `
          <div class="rec-name">${biz.name}</div>
          <div class="rec-meta">${biz.category} &nbsp;·&nbsp;
            <span class="rec-stars">${stars}</span> ${biz.avg_rating}
          </div>`;

        card.appendChild(logoDiv);
        card.appendChild(info);
        recsList.appendChild(card);
      });

    } catch {
      // Handle network/API errors with user-friendly message
      recsList.innerHTML = `<p class="rec-empty">Couldn't load recommendations right now.</p>`;
    }
  }

// ── End of Widget Module ───────────────────────────────────────────────────
})();
