(() => {
  const key = "bookmark-theme";
  const systemTheme = window.matchMedia("(prefers-color-scheme: dark)");
  const root = document.documentElement;

  function readTheme() {
    try {
      const saved = localStorage.getItem(key);
      return saved === "light" || saved === "dark" ? saved : null;
    } catch {
      return null;
    }
  }

  let selectedTheme = readTheme();

  function applyTheme() {
    const theme = selectedTheme ?? (systemTheme.matches ? "dark" : "light");
    if (root.dataset.theme && root.dataset.theme !== theme) {
      root.dataset.themeChanging = "";
      requestAnimationFrame(() => requestAnimationFrame(() => {
        delete root.dataset.themeChanging;
      }));
    }
    root.dataset.theme = theme;
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.setAttribute("aria-pressed", String(theme === "dark"));
      button.title = theme === "dark" ? "Switch to light mode" : "Switch to dark mode";
    });
  }

  applyTheme();
  systemTheme.addEventListener("change", applyTheme);
  window.addEventListener("storage", (event) => {
    if (event.key === key || event.key === null) {
      selectedTheme = readTheme();
      applyTheme();
    }
  });
  document.addEventListener("DOMContentLoaded", () => {
    applyTheme();
    document.querySelectorAll("[data-theme-toggle]").forEach((button) => {
      button.addEventListener("click", () => {
        selectedTheme = root.dataset.theme === "dark" ? "light" : "dark";
        try {
          localStorage.setItem(key, selectedTheme);
        } catch {
          // Keep the selected theme on this page if storage is unavailable.
        }
        applyTheme();
      });
    });
  });
})();
