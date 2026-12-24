/** Phone and tablet behaviour: the slide-out menu and stacked data tables. */

const sidebar = document.getElementById("sidebar");
const menuButton = document.getElementById("mobileMenuBtn");

const closeMenu = () => sidebar.classList.remove("open");

document.getElementById("navBackdrop").addEventListener("click", closeMenu);
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && sidebar.classList.contains("open")) {
    closeMenu();
    menuButton.focus();
  }
});

// Keep the off-screen menu out of the keyboard and screen-reader order.
const drawerLayout = window.matchMedia("(max-width: 860px)");
function syncMenu() {
  const open = sidebar.classList.contains("open");
  sidebar.inert = drawerLayout.matches && !open;
  menuButton.setAttribute("aria-expanded", String(open));
}
new MutationObserver(syncMenu).observe(sidebar, { attributes: true, attributeFilter: ["class"] });
drawerLayout.addEventListener("change", syncMenu);
syncMenu();

// A newly opened page should start at the top.
document.querySelectorAll(".nav-btn").forEach((button) => {
  button.addEventListener("click", () => window.scrollTo(0, 0));
});

// Tables are built by several modules, so label their cells as they appear.
// The CSS uses these labels when it stacks rows on narrow screens.
function labelTables(root) {
  root.querySelectorAll("table:not(.stack)").forEach((table) => {
    const headings = [...table.querySelectorAll("thead th")].map((th) => th.textContent);
    if (!headings.length) return;
    table.classList.add("stack");
    table.querySelectorAll("tbody tr").forEach((row) => {
      [...row.cells].forEach((cell, index) => {
        if (cell.colSpan === 1 && headings[index]) cell.dataset.label = headings[index];
      });
    });
  });
}

const content = document.querySelector(".content");
labelTables(content);
new MutationObserver(() => labelTables(content)).observe(content, { childList: true, subtree: true });
