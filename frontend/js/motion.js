"use strict";

/* =========================================================================
   PANGID AI — lapisan motion.
   Semua efek dekoratif: tidak mengubah data, tidak memblokir UI, dan
   otomatis nonaktif saat "Kurangi animasi" atau prefers-reduced-motion aktif.
   ========================================================================= */

(function () {
  const root = document.documentElement;
  const reduceQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

  const reduced = () =>
    root.classList.contains("reduced-motion") || reduceQuery.matches;

  const $ = (selector, scope) => (scope || document).querySelector(selector);
  const $$ = (selector, scope) => Array.from((scope || document).querySelectorAll(selector));

  /* -------------------------------------------------- transisi halaman */

  const MAX_STAGGER = 14;

  function tagStagger(view) {
    const targets = $$(".card, .widget, .tabs, .empty", view);
    targets.forEach((node, index) => {
      node.style.setProperty("--i", String(Math.min(index, MAX_STAGGER)));
    });
    $$(".chart .bar", view).forEach((bar, index) => {
      bar.style.setProperty("--i", String(Math.min(index, 7)));
    });
  }

  function enterView() {
    const view = $("#view");
    if (!view) return;
    view.classList.remove("motion-ready");
    if (reduced()) return;
    tagStagger(view);
    // Frame ganda agar browser sempat membuang state animasi sebelumnya.
    requestAnimationFrame(() => {
      requestAnimationFrame(() => view.classList.add("motion-ready"));
    });
  }

  const baseSetView = window.setView;
  if (typeof baseSetView === "function") {
    window.setView = function patchedSetView(html) {
      const view = $("#view");
      if (view) view.classList.remove("motion-ready");
      baseSetView(html);
      enterView();
    };
  }

  /* ------------------------------------------------ progress bar rute */

  const progressBar = $("#route-progress");

  function pulseRoute() {
    if (!progressBar || reduced()) return;
    progressBar.classList.remove("running");
    void progressBar.offsetWidth;
    progressBar.classList.add("running");
    window.setTimeout(() => progressBar.classList.remove("running"), 1200);
  }

  /* ------------------------------------------------------ nav runner */

  const nav = $("#nav");
  const runner = nav ? $(".nav-runner", nav) : null;
  let runnerFrame = 0;

  function placeRunner() {
    if (!nav || !runner) return;
    const active = $(".nav-item.active", nav);
    if (!active || window.innerWidth <= 860 || root.classList.contains("side-collapsed")) {
      runner.style.opacity = "0";
      return;
    }
    runner.style.height = `${active.offsetHeight}px`;
    runner.style.transform = `translateY(${active.offsetTop}px)`;
    runner.style.opacity = "1";
  }

  function scheduleRunner() {
    cancelAnimationFrame(runnerFrame);
    runnerFrame = requestAnimationFrame(() => requestAnimationFrame(placeRunner));
  }

  /* ---------------------------------------------------- riak tombol */

  function spawnRipple(target, event) {
    if (reduced()) return;
    const rect = target.getBoundingClientRect();
    const size = Math.max(rect.width, rect.height) * 1.2;
    const ripple = document.createElement("span");
    ripple.className = "ripple";
    ripple.style.width = `${size}px`;
    ripple.style.height = `${size}px`;
    ripple.style.left = `${event.clientX - rect.left - size / 2}px`;
    ripple.style.top = `${event.clientY - rect.top - size / 2}px`;
    target.appendChild(ripple);
    window.setTimeout(() => ripple.remove(), 700);
  }

  document.addEventListener("pointerdown", (event) => {
    const target = event.target.closest(".btn, .tab, .nav-item, .conv-item, .quiz-option");
    if (target) spawnRipple(target, event);
  });

  /* ------------------------------------------------------ cursor glow */

  const glow = $("#cursor-glow");
  const finePointer = window.matchMedia("(pointer: fine)");
  const pointer = { x: window.innerWidth / 2, y: window.innerHeight / 2 };
  const eased = { x: pointer.x, y: pointer.y };
  let glowFrame = 0;
  let idleTimer = 0;

  function renderGlow() {
    if (reduced()) {
      glow.classList.remove("on");
      glowFrame = 0;
      return;
    }
    eased.x += (pointer.x - eased.x) * 0.12;
    eased.y += (pointer.y - eased.y) * 0.12;
    glow.style.transform = `translate3d(${eased.x}px, ${eased.y}px, 0)`;
    glowFrame = requestAnimationFrame(renderGlow);
  }

  function enableGlow() {
    if (!glow || !finePointer.matches || reduced()) return;
    glow.classList.add("on");
    if (!glowFrame) glowFrame = requestAnimationFrame(renderGlow);
    window.clearTimeout(idleTimer);
    idleTimer = window.setTimeout(() => glow.classList.remove("on"), 2400);
  }

  window.addEventListener(
    "pointermove",
    (event) => {
      pointer.x = event.clientX;
      pointer.y = event.clientY;
      enableGlow();
    },
    { passive: true },
  );

  window.addEventListener(
    "pointerleave",
    () => {
      if (!glow) return;
      glow.classList.remove("on");
      cancelAnimationFrame(glowFrame);
      glowFrame = 0;
    },
    { passive: true },
  );

  /* --------------------------------------------------------- toast */

  const baseToast = window.toast;
  if (typeof baseToast === "function") {
    window.toast = function patchedToast(message, kind) {
      baseToast(message, kind || "");
      const element = $("#toast");
      if (!element) return;
      // CSS animation hanya berjalan sekali per elemen; reset agar terasa hidup.
      element.style.animation = "none";
      void element.offsetWidth;
      element.style.animation = "";
    };
  }

  /* ----------------------------------------------------------- setup */

  function syncAll() {
    scheduleRunner();
    if (!reduced()) {
      const view = $("#view");
      if (view && view.firstElementChild && !view.classList.contains("motion-ready")) {
        enterView();
      }
    }
  }

  function bind() {
    window.addEventListener("hashchange", () => {
      pulseRoute();
      syncAll();
      window.setTimeout(placeRunner, 120);
    });

    document.addEventListener("click", (event) => {
      if (event.target.closest('.nav-item, [data-goto], [data-page]')) {
        pulseRoute();
        window.setTimeout(placeRunner, 80);
      }
    });

    const moreToggle = $("#nav-more-toggle");
    if (moreToggle) {
      moreToggle.addEventListener("click", () => window.setTimeout(placeRunner, 60));
    }

    const handle = $("#sidebar-handle");
    if (handle) {
      handle.addEventListener("click", () => window.setTimeout(placeRunner, 120));
    }

    const sidebar = $("#sidebar");
    if (sidebar) {
      sidebar.addEventListener("transitionend", placeRunner);
      sidebar.addEventListener("scroll", placeRunner, { passive: true });
    }
    if (nav) nav.addEventListener("scroll", placeRunner, { passive: true });

    let resizeTimer = 0;
    window.addEventListener("resize", () => {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(placeRunner, 140);
    });

    // Saat halaman di-render ulang tanpa lewat setView (mis. tab settings).
    const view = $("#view");
    if (view) {
      const observer = new MutationObserver(() => {
        if (!reduced()) tagStagger(view);
      });
      observer.observe(view, { childList: true });
    }

    syncAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
