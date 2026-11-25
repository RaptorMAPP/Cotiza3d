/**
 * matriz3dlab - Script Principal Frontend
 * Estilo: Enterprise / Modular (Atlas Design System v1.0.0)
 * Control de tema accesible, navegación lateral responsive y telemetría HTMX.
 */

document.addEventListener("DOMContentLoaded", () => {
  // =========================================================================
  // 1. Manejo Accesible de Tema (Claro / Oscuro) con Persistencia
  // =========================================================================
  const themeToggleBtn = document.getElementById("theme-toggle");
  const darkIcon = document.getElementById("theme-toggle-dark-icon");
  const lightIcon = document.getElementById("theme-toggle-light-icon");
  const themeLabel = document.getElementById("theme-toggle-label");

  function applyTheme(theme) {
    if (theme === "dark") {
      document.documentElement.setAttribute("data-theme", "dark");
      document.documentElement.classList.add("dark");
      if (darkIcon) darkIcon.classList.add("hidden");
      if (lightIcon) lightIcon.classList.remove("hidden");
      if (themeLabel) themeLabel.textContent = "Tema Claro";
      if (themeToggleBtn) themeToggleBtn.setAttribute("aria-label", "Cambiar a tema claro");
    } else {
      document.documentElement.setAttribute("data-theme", "light");
      document.documentElement.classList.remove("dark");
      if (lightIcon) lightIcon.classList.add("hidden");
      if (darkIcon) darkIcon.classList.remove("hidden");
      if (themeLabel) themeLabel.textContent = "Tema Oscuro";
      if (themeToggleBtn) themeToggleBtn.setAttribute("aria-label", "Cambiar a tema oscuro");
    }
  }

  // Leer preferencia inicial
  let savedTheme = "light";
  try {
    savedTheme = localStorage.getItem("color-theme") || 
      (window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  } catch (e) {
    savedTheme = "light";
  }
  applyTheme(savedTheme);

  if (themeToggleBtn) {
    themeToggleBtn.addEventListener("click", () => {
      const currentTheme = document.documentElement.getAttribute("data-theme") || "light";
      const nextTheme = currentTheme === "dark" ? "light" : "dark";
      applyTheme(nextTheme);
      try {
        localStorage.setItem("color-theme", nextTheme);
      } catch (e) {
        // Fallback si localStorage está bloqueado
      }
    });
  }

  // =========================================================================
  // 2. Control de Barra Lateral (Sidebar) en Dispositivos Móviles
  // =========================================================================
  const mobileMenuBtn = document.getElementById("mobile-menu-btn");
  const sidebar = document.getElementById("app-sidebar");
  const sidebarOverlay = document.getElementById("sidebar-overlay");

  function openSidebar() {
    if (sidebar) {
      sidebar.classList.add("open");
      if (sidebarOverlay) sidebarOverlay.classList.remove("hidden");
      if (mobileMenuBtn) mobileMenuBtn.setAttribute("aria-expanded", "true");
    }
  }

  function closeSidebar() {
    if (sidebar) {
      sidebar.classList.remove("open");
      if (sidebarOverlay) sidebarOverlay.classList.add("hidden");
      if (mobileMenuBtn) mobileMenuBtn.setAttribute("aria-expanded", "false");
    }
  }

  if (mobileMenuBtn) {
    mobileMenuBtn.addEventListener("click", () => {
      if (sidebar && sidebar.classList.contains("open")) {
        closeSidebar();
      } else {
        openSidebar();
      }
    });
  }

  if (sidebarOverlay) {
    sidebarOverlay.addEventListener("click", closeSidebar);
  }

  // Cerrar sidebar con Escape en móvil
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && sidebar && sidebar.classList.contains("open")) {
      closeSidebar();
    }
  });

  // =========================================================================
  // 3. Telemetría y Feedback Visual HTMX
  // =========================================================================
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

  document.body.addEventListener("htmx:beforeRequest", (evt) => {
    const summaryCard = document.getElementById("summary-card");
    if (summaryCard) {
      summaryCard.classList.add("opacity-80");
    }
  });

  document.body.addEventListener("htmx:afterRequest", (evt) => {
    const summaryCard = document.getElementById("summary-card");
    if (summaryCard) {
      summaryCard.classList.remove("opacity-80");
    }
  });
});
