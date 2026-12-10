/* Widget reutilizável do sino de notificações/alertas no header — modellame */
(function initAlertsBell() {
  const mount = document.getElementById("alertsBellMount");
  if (!mount) return;

  mount.innerHTML = `
    <div class="alerts-bell-wrapper" id="alertsBellWrapper">
      <button
        type="button"
        class="alerts-bell-btn"
        id="alertsBellBtn"
        aria-label="Abrir notificações e alertas"
        aria-expanded="false"
        aria-haspopup="true"
      >
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M15 17H20L18.6 15.6C18.2 15.2 18 14.7 18 14.2V11C18 7.9 15.8 5.4 12.9 5.1V4.5C12.9 3.7 12.5 3 12 3C11.5 3 11.1 3.7 11.1 4.5V5.1C8.2 5.4 6 7.9 6 11V14.2C6 14.7 5.8 15.2 5.4 15.6L4 17H9M15 17V18C15 19.7 13.7 21 12 21C10.3 21 9 19.7 9 18V17M15 17H9"
            stroke="currentColor"
            stroke-width="1.8"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
        <span class="alerts-bell-badge" id="alertsBellBadge" hidden>0</span>
      </button>

      <div class="alerts-dropdown" id="alertsDropdown" role="region" aria-label="Notificações">
        <div class="alerts-dropdown-header">
          <h3 class="alerts-dropdown-title">
            Notificações
            <span class="alerts-count-pill" id="alertsCountPill">0</span>
          </h3>
          <button type="button" class="alerts-mark-all" id="alertsMarkAllBtn">
            Marcar todas como lidas
          </button>
        </div>
        <div class="alerts-list" id="alertsList">
          <div class="alerts-empty">A carregar notificações...</div>
        </div>
      </div>
    </div>
  `;

  const wrapper = document.getElementById("alertsBellWrapper");
  const bellBtn = document.getElementById("alertsBellBtn");
  const badge = document.getElementById("alertsBellBadge");
  const dropdown = document.getElementById("alertsDropdown");
  const countPill = document.getElementById("alertsCountPill");
  const markAllBtn = document.getElementById("alertsMarkAllBtn");
  const listEl = document.getElementById("alertsList");

  let alertsState = { unread_count: 0, items: [] };

  function escapeHtml(val) {
    return String(val ?? "").replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    }[c]));
  }

  function formatRelativeTime(iso) {
    if (!iso) return "";
    const diffMs = Date.now() - new Date(iso).getTime();
    const mins = Math.max(0, Math.floor(diffMs / 60000));
    if (mins < 1) return "agora";
    if (mins < 60) return `há ${mins} min`;
    const hours = Math.floor(mins / 60);
    if (hours < 24) return `há ${hours}h`;
    const days = Math.floor(hours / 24);
    return `há ${days}d`;
  }

  function render() {
    const unread = alertsState.unread_count || 0;
    badge.textContent = unread > 99 ? "99+" : String(unread);
    badge.hidden = unread === 0;
    countPill.textContent = String(unread);
    markAllBtn.style.display = unread > 0 ? "inline-block" : "none";

    if (!alertsState.items.length) {
      listEl.innerHTML = '<div class="alerts-empty">Sem notificações neste momento.</div>';
      return;
    }

    listEl.innerHTML = alertsState.items.map((item) => {
      const stateClass = item.is_unread ? `unread tone-${item.tone}` : "read";
      const dotClass = item.is_unread ? item.tone : "read";
      const codeHtml = item.equipment_code
        ? (item.equipment_url
            ? `<a class="alert-code" href="${escapeHtml(item.equipment_url)}" target="_blank" rel="noopener">${escapeHtml(item.equipment_code)} ↗</a>`
            : `<span class="alert-code">${escapeHtml(item.equipment_code)}</span>`)
        : "<span></span>";

      const actionHtml = item.is_unread
        ? `<button type="button" class="alert-seen-btn" data-mark-read="${item.id}">Marcar como vista</button>`
        : `<span class="alert-seen-label">✓ Vista</span>`;

      return `
        <div class="alert-row ${stateClass}">
          <span class="alert-dot ${dotClass}" aria-hidden="true"></span>
          <div class="alert-body">
            <div class="alert-top-line">
              <span class="alert-title">${escapeHtml(item.title)}</span>
              <span class="alert-time">${formatRelativeTime(item.triggered_at)}</span>
            </div>
            <p class="alert-msg">${escapeHtml(item.message)}</p>
            <div class="alert-footer">
              ${codeHtml}
              ${actionHtml}
            </div>
          </div>
        </div>
      `;
    }).join("");

    listEl.querySelectorAll("[data-mark-read]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const alertId = btn.dataset.markRead;
        btn.disabled = true;
        try {
          const res = await fetch(`/api/v1/alerts/${alertId}/read`, { method: "POST" });
          if (res.ok) await loadAlerts();
        } finally {
          btn.disabled = false;
        }
      });
    });
  }

  async function loadAlerts() {
    try {
      const res = await fetch("/api/v1/alerts");
      if (!res.ok) throw new Error("Falha ao carregar alertas.");
      alertsState = await res.json();
      render();
    } catch {
      listEl.innerHTML = '<div class="alerts-empty">Não foi possível carregar as notificações.</div>';
    }
  }

  bellBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const isOpen = dropdown.classList.toggle("open");
    bellBtn.setAttribute("aria-expanded", String(isOpen));
    if (isOpen) loadAlerts();
  });

  markAllBtn.addEventListener("click", async () => {
    markAllBtn.disabled = true;
    try {
      const res = await fetch("/api/v1/alerts/read-all", { method: "POST" });
      if (res.ok) await loadAlerts();
    } finally {
      markAllBtn.disabled = false;
    }
  });

  document.addEventListener("click", (e) => {
    if (!wrapper.contains(e.target)) {
      dropdown.classList.remove("open");
      bellBtn.setAttribute("aria-expanded", "false");
    }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      dropdown.classList.remove("open");
      bellBtn.setAttribute("aria-expanded", "false");
    }
  });

  loadAlerts();
})();
