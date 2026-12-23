/**
 * SoloFlow AI — Minimal Vanilla JavaScript
 * Responsibilities:
 *   1. Mobile navigation drawer toggle
 *   2. Directory category filter & instant keyword search
 *   3. One-click copy button for workflow blueprint templates
 *
 * Maintenance Note (Kit EN Embed):
 *   When the English Kit form is ready, search the repository for:
 *     TODO: Replace with SoloFlow-en-Inline
 *   and replace each placeholder block in /en/ pages and /_templates/workflow-en.html
 *   with the official SoloFlow-en-Inline Kit JS embed code.
 *
 * Maintenance Note (Domain):
 *   Default production domain is https://soloflow-ai.pages.dev
 *   If Cloudflare Pages assigns a different subdomain or custom domain, batch-replace
 *   https://soloflow-ai.pages.dev across HTML, robots.txt, and sitemap.xml.
 */

(function () {
  "use strict";

  /* 1. Mobile Navigation Menu Toggle */
  function initMobileMenu() {
    var toggle = document.getElementById("mobile-menu-toggle");
    var drawer = document.getElementById("mobile-nav-drawer");
    if (!toggle || !drawer) return;

    toggle.addEventListener("click", function () {
      var expanded = toggle.getAttribute("aria-expanded") === "true";
      toggle.setAttribute("aria-expanded", String(!expanded));
      drawer.classList.toggle("is-open", !expanded);
    });
  }

  /* 2. Directory Category Filter & Keyword Search */
  function initDirectoryFilters() {
    var searchInput = document.getElementById("workflow-search");
    var pills = document.querySelectorAll("[data-filter-category]");
    var cards = document.querySelectorAll("[data-workflow-card]");
    var countEl = document.getElementById("results-count");
    var emptyEl = document.getElementById("empty-results");

    if (!cards.length) return;

    var activeCategory = "all";

    function applyFilter() {
      var query = searchInput ? searchInput.value.trim().toLowerCase() : "";
      var visible = 0;

      cards.forEach(function (card) {
        var cardCat = card.getAttribute("data-category") || "";
        var searchText = (
          card.getAttribute("data-search") ||
          card.textContent ||
          ""
        ).toLowerCase();

        var matchesCat = activeCategory === "all" || cardCat === activeCategory;
        var matchesQuery = !query || searchText.indexOf(query) !== -1;

        if (matchesCat && matchesQuery) {
          card.classList.remove("is-hidden");
          visible += 1;
        } else {
          card.classList.add("is-hidden");
        }
      });

      if (countEl) {
        var tpl = countEl.getAttribute("data-count-template");
        if (tpl) {
          countEl.textContent = tpl.replace("{n}", String(visible));
        } else {
          countEl.textContent = String(visible);
        }
      }

      if (emptyEl) {
        emptyEl.classList.toggle("is-visible", visible === 0);
      }
    }

    pills.forEach(function (pill) {
      pill.addEventListener("click", function () {
        activeCategory = pill.getAttribute("data-filter-category") || "all";
        pills.forEach(function (btn) {
          var isMatch = btn === pill;
          btn.classList.toggle("is-active", isMatch);
          btn.setAttribute("aria-pressed", String(isMatch));
        });
        applyFilter();
      });
    });

    if (searchInput) {
      searchInput.addEventListener("input", applyFilter);
    }

    applyFilter();
  }

  /* 3. Copy Blueprint Template Button */
  function initCopyButtons() {
    var buttons = document.querySelectorAll("[data-copy-target]");
    if (!buttons.length) return;

    function fallbackCopy(text) {
      var textarea = document.createElement("textarea");
      textarea.value = text;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.select();
      try {
        document.execCommand("copy");
      } catch (err) {
        /* Silent fallback failure */
      }
      document.body.removeChild(textarea);
    }

    buttons.forEach(function (btn) {
      btn.addEventListener("click", function () {
        var targetId = btn.getAttribute("data-copy-target");
        var source = document.getElementById(targetId);
        if (!source) return;

        var text = source.textContent || "";
        var defaultLabel = btn.getAttribute("data-label-default") || btn.textContent;
        var copiedLabel = btn.getAttribute("data-label-copied") || "Copied!";

        function showFeedback() {
          btn.textContent = copiedLabel;
          btn.classList.add("is-copied");
          window.setTimeout(function () {
            btn.textContent = defaultLabel;
            btn.classList.remove("is-copied");
          }, 2000);
        }

        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard
            .writeText(text)
            .then(showFeedback)
            .catch(function () {
              fallbackCopy(text);
              showFeedback();
            });
        } else {
          fallbackCopy(text);
          showFeedback();
        }
      });
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    initMobileMenu();
    initDirectoryFilters();
    initCopyButtons();
  });
})();
