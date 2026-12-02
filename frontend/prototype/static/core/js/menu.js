// Opens and closes the sidebar on small screens.
// On wide screens the sidebar always shows, so nothing here changes it.

const sidebar = document.getElementById("sidebar");
const backdrop = document.getElementById("sidebar-backdrop");
const openButtons = document.querySelectorAll("[data-menu-open]");

function setMenuOpen(open) {
  sidebar.classList.toggle("-translate-x-full", !open);
  backdrop.classList.toggle("hidden", !open);
  document.body.classList.toggle("overflow-hidden", open);
  openButtons.forEach((button) => button.setAttribute("aria-expanded", String(open)));
}

if (sidebar && backdrop) {
  openButtons.forEach((button) => button.addEventListener("click", () => setMenuOpen(true)));

  document.querySelectorAll("[data-menu-close]").forEach((element) =>
    element.addEventListener("click", () => setMenuOpen(false))
  );

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") setMenuOpen(false);
  });

  // If the window grows to desktop size while the menu is open, reset it.
  window.matchMedia("(min-width: 64rem)").addEventListener("change", (event) => {
    if (event.matches) setMenuOpen(false);
  });
}
