(() => {
  const link = document.querySelector("[data-logout-open]");
  const dialog = document.getElementById("logout-dialog");
  if (!link || typeof dialog?.showModal !== "function") return;

  link.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.button !== 0 || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    event.preventDefault();
    if (!dialog.open) dialog.showModal();
  });
})();
