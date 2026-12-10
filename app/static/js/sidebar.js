/* Controle compartilhado do shell SOTER: barra lateral recolhível, ícones Lucide e toast */
(function initSharedShell() {
  const shell = document.querySelector('#dashboardShell');
  const sideMenu = document.querySelector('#sideMenu');
  const backdrop = document.querySelector('#sideBackdrop');
  const collapseBtn = document.querySelector('#sideCollapseBtn');
  const menuToggle = document.querySelector('#menuToggle');
  const isMobile = () => window.matchMedia('(max-width: 820px)').matches;

  function closeMobile() {
    if (sideMenu) sideMenu.classList.remove('open');
    if (backdrop) backdrop.hidden = true;
  }

  function toggle() {
    if (isMobile()) {
      const open = sideMenu && sideMenu.classList.toggle('open');
      if (backdrop) backdrop.hidden = !open;
    } else if (shell) {
      const collapsed = shell.classList.toggle('sidebar-collapsed');
      try { localStorage.setItem('soter_sidebar_collapsed', collapsed ? '1' : '0'); } catch {}
    }
  }

  if (shell) {
    try {
      if (localStorage.getItem('soter_sidebar_collapsed') === '1') {
        shell.classList.add('sidebar-collapsed');
      }
    } catch {}
  }

  if (collapseBtn) collapseBtn.addEventListener('click', toggle);
  if (menuToggle) menuToggle.addEventListener('click', toggle);
  if (backdrop) backdrop.addEventListener('click', closeMobile);

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && isMobile()) closeMobile();
  });

  // Helper global de notificação toast
  window.soterNotify = function soterNotify(message, durationMs = 2800) {
    const toast = document.querySelector('#toast');
    if (!toast) return;
    toast.textContent = message;
    toast.classList.add('show');
    window.clearTimeout(toast._hideTimer);
    toast._hideTimer = window.setTimeout(() => toast.classList.remove('show'), durationMs);
  };

  window.soterCloseMobileSidebar = closeMobile;

  if (window.lucide && typeof window.lucide.createIcons === 'function') {
    window.lucide.createIcons();
  }
})();
