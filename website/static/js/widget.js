// Minimal AI Q&A widget client (streams plain text chunks from /api/ai_chat)
(function () {
  function el(tag, cls, html) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (html !== undefined) e.innerHTML = html;
    return e;
  }

  // Build UI
  const wrapper = el("div", "ai-widget-wrapper");
  wrapper.innerHTML = `
  <button id="ai-widget-toggle" class="ai-toggle" aria-label="Ask AI">💬</button>
  <div id="ai-widget-panel" class="ai-panel" hidden>
    <div class="ai-header">
      <strong>Q&A Assistant</strong>
      <button id="ai-widget-close" class="ai-close" aria-label="Close">✕</button>
    </div>
    <div id="ai-messages" class="ai-messages" aria-live="polite"></div>
    <form id="ai-form" class="ai-form">
      <input id="ai-input" type="text" placeholder="Ask a question…" autocomplete="off" required />
      <button type="submit" class="ai-send">Send</button>
    </form>
  </div>
  `;

  document.body.appendChild(wrapper);

  // Basic styles
  const style = el("style");
  style.textContent = `
  .ai-widget-wrapper { position: fixed; right: 18px; bottom: 18px; z-index: 1200; }
  .ai-toggle { width:56px;height:56px;border-radius:28px;border:none;background:#0b74de;color:#fff;font-size:22px;box-shadow:0 6px 18px rgba(11,116,222,.25);cursor:pointer }
  .ai-panel { width:320px;height:420px;background:#fff;border-radius:10px;box-shadow:0 12px 40px rgba(2,6,23,.3);display:flex;flex-direction:column;overflow:hidden }
  .ai-panel[hidden] { display: none; }
  .ai-header { padding:10px 12px;background:#f6f9ff;border-bottom:1px solid #eee;display:flex;justify-content:space-between;align-items:center }
  .ai-close{border:none;background:transparent;cursor:pointer}
  .ai-messages{padding:10px;flex:1;overflow:auto;font-size:14px;display:flex;flex-direction:column;gap:8px}
  .ai-msg{padding:8px 10px;border-radius:8px;max-width:92%}
  .ai-msg.user{align-self:flex-end;background:#0b74de;color:#fff}
  .ai-msg.assistant{align-self:flex-start;background:#f1f3f5;color:#000}
  .ai-form{display:flex;border-top:1px solid #eee;padding:8px}
  .ai-form input{flex:1;padding:8px;border:1px solid #ddd;border-radius:6px;margin-right:8px}
  .ai-send{background:#0b74de;color:#fff;border:none;padding:8px 10px;border-radius:6px;cursor:pointer}
  `;
  document.head.appendChild(style);

  const toggle = document.getElementById("ai-widget-toggle");
  const panel = document.getElementById("ai-widget-panel");
  const closeBtn = document.getElementById("ai-widget-close");
  const messages = document.getElementById("ai-messages");
  const form = document.getElementById("ai-form");
  const input = document.getElementById("ai-input");

  // Start collapsed; toggle button expands/collapses the panel.
  toggle.setAttribute("aria-expanded", "false");
  toggle.addEventListener("click", () => {
    const willOpen = panel.hidden;
    panel.hidden = !panel.hidden;
    toggle.setAttribute("aria-expanded", String(willOpen));
    if (willOpen) input.focus();
  });
  closeBtn.addEventListener("click", () => {
    panel.hidden = true;
    toggle.setAttribute("aria-expanded", "false");
  });

  function appendMessage(text, cls) {
    const m = el("div", "ai-msg " + cls);
    m.textContent = text;
    messages.appendChild(m);
    messages.scrollTop = messages.scrollHeight;
    return m;
  }

  async function streamReply(prompt, bubble) {
    try {
      const res = await fetch("/api/ai_chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt }),
      });
      if (!res.ok) {
        // Try to show useful error details from JSON or raw text
        let err = {};
        try {
          err = await res.json();
        } catch (e) {
          try {
            const t = await res.text();
            bubble.textContent = t || "Upstream error";
            return;
          } catch (e2) {
            bubble.textContent = "Upstream error";
            return;
          }
        }
        bubble.textContent = err.details || err.error || "Upstream error";
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let done = false;
      let text = "";
      while (!done) {
        const { value, done: d } = await reader.read();
        done = d;
        if (value) {
          text += decoder.decode(value, { stream: true });
          bubble.textContent = text;
          messages.scrollTop = messages.scrollHeight;
        }
      }
    } catch (err) {
      bubble.textContent = "Network error";
    }
  }

  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const prompt = input.value.trim();
    if (!prompt) return;
    input.value = "";
    const userBubble = appendMessage(prompt, "user");
    const assistantBubble = appendMessage("Thinking…", "assistant");
    input.disabled = true;
    try {
      await streamReply(prompt, assistantBubble);
    } finally {
      input.disabled = false;
      input.focus();
    }
  });
})();
