/**
 * Cotiza3D - Motor Ligero de Internacionalización Cliente (ES / EN)
 * Cambia el idioma en caliente mediante cookies + localStorage sin recargar ni perder el estado del formulario.
 */

(function () {
  function getInitialLang() {
    const cookieMatch = document.cookie.match(/(?:^|;\s*)app_lang=(es|en)/);
    if (cookieMatch) return cookieMatch[1];
    try {
      const stored = localStorage.getItem("app_lang");
      if (stored === "es" || stored === "en") return stored;
    } catch (e) {}
    return document.documentElement.getAttribute("data-default-lang") || "es";
  }

  function applyTranslations(lang) {
    const dicts = window.COTIZA3D_I18N || {};
    const dict = dicts[lang] || dicts.es || {};

    document.documentElement.setAttribute("lang", lang);
    document.documentElement.setAttribute("data-lang", lang);

    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.getAttribute("data-i18n");
      if (key && dict[key]) {
        el.textContent = dict[key];
      }
    });

    document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
      const key = el.getAttribute("data-i18n-placeholder");
      if (key && dict[key]) {
        el.setAttribute("placeholder", dict[key]);
      }
    });

    document.querySelectorAll("[data-i18n-title]").forEach((el) => {
      const key = el.getAttribute("data-i18n-title");
      if (key && dict[key]) {
        el.setAttribute("title", dict[key]);
      }
    });

    const btnEs = document.getElementById("lang-btn-es");
    const btnEn = document.getElementById("lang-btn-en");
    if (btnEs && btnEn) {
      btnEs.className = lang === "es"
        ? "px-1.5 py-0.5 rounded bg-[var(--accent)] text-white font-bold"
        : "px-1.5 py-0.5 rounded text-[var(--muted)] hover:text-[var(--text)]";
      btnEn.className = lang === "en"
        ? "px-1.5 py-0.5 rounded bg-[var(--accent)] text-white font-bold"
        : "px-1.5 py-0.5 rounded text-[var(--muted)] hover:text-[var(--text)]";
    }
  }

  function setAppLanguage(lang) {
    const normalized = lang === "en" ? "en" : "es";
    document.cookie = "app_lang=" + normalized + "; path=/; max-age=31536000; SameSite=Lax";
    try {
      localStorage.setItem("app_lang", normalized);
    } catch (e) {}
    applyTranslations(normalized);
  }

  window.setAppLanguage = setAppLanguage;
  window.applyCotiza3dI18n = applyTranslations;

  document.addEventListener("DOMContentLoaded", () => {
    const activeLang = getInitialLang();
    applyTranslations(activeLang);

    const toggleBtn = document.getElementById("lang-switcher");
    if (toggleBtn) {
      toggleBtn.addEventListener("click", (e) => {
        const targetLang = e.target.getAttribute("data-set-lang");
        if (targetLang) {
          setAppLanguage(targetLang);
        } else {
          const current = document.documentElement.getAttribute("data-lang") || "es";
          setAppLanguage(current === "es" ? "en" : "es");
        }
      });
    }

    document.body.addEventListener("htmx:afterSwap", () => {
      const current = document.documentElement.getAttribute("data-lang") || getInitialLang();
      applyTranslations(current);
    });
  });
})();
