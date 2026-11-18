/**
 * matriz3dlab - Script Principal Frontend
 * Control de tema oscuro/claro, menú móvil y feedback reactivo HTMX.
 */

document.addEventListener("DOMContentLoaded", () => {
  // 1. Manejo de Modo Oscuro / Claro
  const themeToggleBtn = document.getElementById("theme-toggle");
  const darkIcon = document.getElementById("theme-toggle-dark-icon");
  const lightIcon = document.getElementById("theme-toggle-light-icon");

  function updateIcons() {
    const isDark = document.documentElement.classList.contains("dark");
    if (darkIcon && lightIcon) {
      if (isDark) {
        darkIcon.classList.add("hidden");
        lightIcon.classList.remove("hidden");
      } else {
        lightIcon.classList.add("hidden");
        darkIcon.classList.remove("hidden");
      }
    }
  }

  updateIcons();

  if (themeToggleBtn) {
    themeToggleBtn.addEventListener("click", () => {
      if (document.documentElement.classList.contains("dark")) {
        document.documentElement.classList.remove("dark");
        localStorage.setItem("color-theme", "light");
      } else {
        document.documentElement.classList.add("dark");
        localStorage.setItem("color-theme", "dark");
      }
      updateIcons();
    });
  }

  // 2. Control de menú para móviles
  const mobileMenuBtn = document.getElementById("mobile-menu-btn");
  const mobileMenu = document.getElementById("mobile-menu");

  if (mobileMenuBtn && mobileMenu) {
    mobileMenuBtn.addEventListener("click", () => {
      mobileMenu.classList.toggle("hidden");
    });
  }

  // 3. Feedback Visual y Telemetría HTMX
  document.body.addEventListener("htmx:afterSwap", (evt) => {
    if (evt.detail.target.id === "summary-card") {
      const displayTotal = document.getElementById("display-total-price");
      if (displayTotal) {
        displayTotal.classList.add("updated-pulse");
        setTimeout(() => {
          displayTotal.classList.remove("updated-pulse");
        }, 350);
      }
    }
  });

  // Manejo de estado en vuelo para telemetría
  document.body.addEventListener("htmx:beforeRequest", (evt) => {
    const summaryCard = document.getElementById("summary-card");
    if (summaryCard) {
      summaryCard.classList.add("opacity-95");
    }
  });

  document.body.addEventListener("htmx:afterRequest", (evt) => {
    const summaryCard = document.getElementById("summary-card");
    if (summaryCard) {
      summaryCard.classList.remove("opacity-95");
    }
  });
});
