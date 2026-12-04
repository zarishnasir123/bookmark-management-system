(() => {
  const sidebar = document.getElementById("sidebar");
  const backdrop = document.getElementById("sidebar-backdrop");
  const workspace = document.getElementById("workspace-shell");
  const opener = document.querySelector("[data-menu-open]");
  const closer = sidebar?.querySelector("[data-menu-close]");
  if (!sidebar || !backdrop || !workspace || !opener || !closer) return;

  const desktop = window.matchMedia("(min-width: 64rem)");
  let menuOpen = false;

  function updateMenu(open, restoreFocus = false) {
    menuOpen = open && !desktop.matches;
    sidebar.inert = !desktop.matches && !menuOpen;
    sidebar.classList.toggle("-translate-x-full", !menuOpen);
    backdrop.hidden = !menuOpen;
    workspace.inert = menuOpen;
    document.body.classList.toggle("overflow-hidden", menuOpen);
    opener.setAttribute("aria-expanded", String(menuOpen));

    if (menuOpen) {
      closer.focus();
    } else if (restoreFocus && !desktop.matches) {
      opener.focus();
    }
  }

  opener.addEventListener("click", () => updateMenu(true));
  closer.addEventListener("click", () => updateMenu(false, true));
  backdrop.addEventListener("click", () => updateMenu(false, true));
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && menuOpen && !document.querySelector("dialog[open]")) {
      updateMenu(false, true);
    }
  });
  desktop.addEventListener("change", () => {
    updateMenu(false, sidebar.contains(document.activeElement));
  });
  updateMenu(false);
})();
