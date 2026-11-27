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

  /* ------------------------------------------------ reveal saat scroll */

  const revealObserver = "IntersectionObserver" in window
    ? new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (!entry.isIntersecting) return;
            entry.target.classList.add("in-view");
            revealObserver.unobserve(entry.target);
          });
        },
        { rootMargin: "0px 0px -10% 0px" },
      )
    : null;

  /* Kartu di bawah lipatan tidak ikut animasi masuk halaman; mereka
     menunggu sampai benar-benar terlihat. */
  function markBelowFold(view) {
    if (!revealObserver) return;
    const fold = window.innerHeight * 0.92;
    $$(".card, .widget, .tabs, .empty", view).forEach((node) => {
      node.classList.remove("reveal", "in-view");
      revealObserver.unobserve(node);
      if (node.getBoundingClientRect().top < fold) return;
      node.classList.add("reveal");
      revealObserver.observe(node);
    });
  }

  function clearReveal() {
    if (revealObserver) revealObserver.disconnect();
    $$(".reveal").forEach((node) => node.classList.remove("reveal", "in-view"));
  }

  const COUNT_MS = 700;

  /* Tulis nilai akhir semua angka; idempoten dan dipakai sebagai jaring aman. */
  function settleCounts(scope) {
    $$("[data-count]", scope).forEach((node) => {
      node.textContent = node.dataset.count;
    });
  }

  /* Angka dengan [data-count] dihitung naik sekali saat kartu masuk.
     rAF berhenti saat tab tidak aktif, jadi nilai akhir juga dijamin oleh
     timer dan oleh settle saat tab disembunyikan. Saat animasi dimatikan,
     angka asli dari HTML tidak disentuh sama sekali. */
  function animateCounts(scope) {
    const nodes = $$("[data-count]", scope).filter(
      (node) => Number(node.dataset.count) > 0,
    );
    if (!nodes.length || reduced() || document.hidden) return;

    const started = performance.now();
    const tick = (now) => {
      const progress = Math.min(1, (now - started) / COUNT_MS);
      const eased = 1 - Math.pow(1 - progress, 3);
      nodes.forEach((node) => {
        node.textContent = String(Math.round(Number(node.dataset.count) * eased));
      });
      if (progress < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
    window.setTimeout(() => settleCounts(scope), COUNT_MS + 150);
  }

  function enterView() {
    const view = $("#view");
    if (!view) return;
    view.classList.remove("motion-ready");
    if (reduced()) return;
    tagStagger(view);
    markBelowFold(view);
    animateCounts(view);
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

  /* --------------------------------------------------- sapuan tema */

  let sweepNode = null;

  function themeSweep() {
    if (reduced() || (sweepNode && sweepNode.isConnected)) return;
    sweepNode = document.createElement("div");
    sweepNode.className = "theme-sweep";
    sweepNode.setAttribute("aria-hidden", "true");
    document.body.appendChild(sweepNode);
    window.setTimeout(() => {
      if (sweepNode) sweepNode.remove();
      sweepNode = null;
    }, 900);
  }

  /* ----------------------------------------------------------- setup */

  function syncAll() {
    // "Kurangi animasi" bisa dinyalakan kapan saja: jangan tinggalkan kartu
    // yang masih tersembunyi menunggu reveal.
    if (reduced()) clearReveal();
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
        if (reduced()) return;
        tagStagger(view);
        markBelowFold(view);
        animateCounts(view);
      });
      observer.observe(view, { childList: true });
    }

    // Animasi dimatikan (tombol pengaturan atau preferensi OS): tampilkan
    // semua kartu yang mungkin masih menunggu reveal.
    new MutationObserver(() => {
      if (reduced()) clearReveal();
    }).observe(root, { attributes: true, attributeFilter: ["class"] });
    reduceQuery.addEventListener("change", () => {
      if (reduced()) clearReveal();
    });

    // Tab disembunyikan di tengah animasi: langsung tampilkan angka akhir.
    document.addEventListener("visibilitychange", () => {
      if (document.hidden) settleCounts(document);
    });

    // Tema diganti dari topbar atau Settings: beri sapuan radial singkat.
    new MutationObserver((records) => {
      if (records.some((record) => record.attributeName === "data-theme")) themeSweep();
    }).observe(root, { attributes: true, attributeFilter: ["data-theme"] });

    syncAll();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
