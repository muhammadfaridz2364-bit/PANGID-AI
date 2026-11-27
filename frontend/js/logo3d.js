"use strict";

/* =========================================================================
   PANGID AI — logo 3D.
   Heksagon berprisma yang diproyeksikan sendiri di canvas (tanpa library,
   tanpa WebGL, tetap offline). Mengikuti warna tema dan hanya beranimasi
   saat terlihat: loop rAF dihentikan total ketika elemen keluar layar, tab
   disembunyikan, atau "Kurangi animasi" aktif.
   ========================================================================= */

(function () {
  const root = document.documentElement;
  const reduceQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
  const reduced = () =>
    root.classList.contains("reduced-motion") || reduceQuery.matches;

  const HEX = Array.from({ length: 6 }, (_, index) => {
    const angle = (Math.PI / 3) * index - Math.PI / 2;
    return [Math.cos(angle), Math.sin(angle)];
  });

  /* Dua cincin orbit; tiap cincin juga membawa satu titik yang mengorbit. */
  const RINGS = [
    {
      radius: 0.345,
      tilt: 1.05,
      spin: -0.6,
      phase: 0,
      dotSpin: 1,
      dotPhase: 0,
      alpha: 0.42,
      highlight: true,
    },
    {
      radius: 0.39,
      tilt: -0.75 + Math.PI / 2,
      spin: 0.45,
      phase: 1.1,
      dotSpin: -0.72,
      dotPhase: 2.1,
      alpha: 0.32,
      highlight: false,
    },
  ];

  function rgba(color, alpha) {
    const hex = String(color || "").trim().replace(/^#/, "");
    const full = /^[0-9a-f]{3}$/i.test(hex) ? hex.replace(/./g, "$&$&") : hex;
    if (/^[0-9a-f]{6}$/i.test(full)) {
      const int = parseInt(full, 16);
      return `rgba(${(int >> 16) & 255}, ${(int >> 8) & 255}, ${int & 255}, ${alpha})`;
    }
    return `rgba(125, 141, 255, ${alpha})`;
  }

  function readColors() {
    const styles = getComputedStyle(root);
    return {
      a: styles.getPropertyValue("--accent").trim() || "#7d8dff",
      b: styles.getPropertyValue("--accent-2").trim() || "#38e8c8",
    };
  }

  /* Semua logo memakai tema yang sama; dibaca ulang saat tema berganti. */
  let themeColors = readColors();

  const PITCH = -0.42;

  /* 0 = jauh, 1 = paling dekat kamera. */
  function depthFactor(z, radius) {
    return Math.max(0, Math.min(1, (z + radius) / (radius * 2)));
  }

  function tracePolygon(ctx, points) {
    ctx.beginPath();
    points.forEach((point, index) => {
      if (index === 0) ctx.moveTo(point.x, point.y);
      else ctx.lineTo(point.x, point.y);
    });
    ctx.closePath();
  }

  function syncSize(instance) {
    const cssWidth = instance.canvas.clientWidth;
    const cssHeight = instance.canvas.clientHeight;
    if (cssWidth < 12 || cssHeight < 12) return false;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    if (
      cssWidth === instance.w &&
      cssHeight === instance.h &&
      dpr === instance.dpr &&
      instance.canvas.width > 1
    ) {
      return true;
    }
    instance.w = cssWidth;
    instance.h = cssHeight;
    instance.dpr = dpr;
    instance.canvas.width = Math.round(cssWidth * dpr);
    instance.canvas.height = Math.round(cssHeight * dpr);
    return true;
  }

  function draw(instance) {
    if (!syncSize(instance)) return;
    const { ctx, w, h, dpr } = instance;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);

    const size = Math.min(w, h);
    const cx = w / 2;
    const cy = h / 2;
    const radius = size * 0.235;
    const depth = size * 0.115;
    const pitch = PITCH + Math.sin(instance.t * 0.0006) * 0.12;
    const cosYaw = Math.cos(instance.yaw);
    const sinYaw = Math.sin(instance.yaw);
    const cosPitch = Math.cos(pitch);
    const sinPitch = Math.sin(pitch);
    const focal = size * 2.9;

    const rotate = (x, y, z) => {
      const x1 = x * cosYaw + z * sinYaw;
      const z1 = -x * sinYaw + z * cosYaw;
      const y1 = y * cosPitch - z1 * sinPitch;
      const z2 = y * sinPitch + z1 * cosPitch;
      const scale = focal / (focal - z2);
      return { x: cx + x1 * scale, y: cy + y1 * scale, z: z2 };
    };

    const accent = themeColors.a;
    const accent2 = themeColors.b;

    const front = [];
    const back = [];
    for (let i = 0; i < 6; i += 1) {
      front.push(rotate(HEX[i][0] * radius, HEX[i][1] * radius, depth));
      back.push(rotate(HEX[i][0] * radius, HEX[i][1] * radius, -depth));
    }

    /* Sisi prisma: isi tembus pandang supaya bentuk 3D terbaca. */
    const faceGradient = ctx.createLinearGradient(
      cx - radius,
      cy - radius,
      cx + radius,
      cy + radius,
    );
    faceGradient.addColorStop(0, rgba(accent, 0.12));
    faceGradient.addColorStop(1, rgba(accent2, 0.05));
    ctx.globalAlpha = 1;
    ctx.fillStyle = faceGradient;
    tracePolygon(ctx, back);
    ctx.fill();
    tracePolygon(ctx, front);
    ctx.fill();

    /* Rusuk prisma, diurutkan dari belakang ke depan. */
    const edges = [];
    for (let i = 0; i < 6; i += 1) {
      edges.push([front[i], front[(i + 1) % 6]]);
      edges.push([back[i], back[(i + 1) % 6]]);
      edges.push([front[i], back[i]]);
    }

    let minZ = Infinity;
    let maxZ = -Infinity;
    edges.forEach(([p, q]) => {
      const z = (p.z + q.z) / 2;
      if (z < minZ) minZ = z;
      if (z > maxZ) maxZ = z;
    });
    const span = Math.max(1, maxZ - minZ);

    edges.sort((first, second) => (first[0].z + first[1].z) - (second[0].z + second[1].z));

    ctx.lineCap = "round";
    const glowOn = size >= 96;

    edges.forEach(([p, q]) => {
      const norm = (((p.z + q.z) / 2) - minZ) / span;
      ctx.strokeStyle = norm > 0.55 ? accent2 : accent;
      ctx.beginPath();
      ctx.moveTo(p.x, p.y);
      ctx.lineTo(q.x, q.y);

      // Glow murah: sapuan lebar transparan, tanpa shadowBlur.
      if (glowOn) {
        ctx.globalAlpha = (0.2 + norm * 0.8) * 0.16;
        ctx.lineWidth = 4 + norm * 4;
        ctx.stroke();
      }

      ctx.globalAlpha = 0.2 + norm * 0.8;
      ctx.lineWidth = 0.9 + norm * 1.15;
      ctx.stroke();
    });

    /* Cincin orbit miring di sekitar prisma. */
    const drawRing = (ringRadius, tilt, phase, lineAlpha, color) => {
      const steps = 56;
      let previous = null;
      for (let i = 0; i <= steps; i += 1) {
        const angle = phase + (i / steps) * Math.PI * 2;
        const x = Math.cos(angle) * ringRadius;
        const z = Math.sin(angle) * ringRadius;
        const point = rotate(x, -z * Math.sin(tilt), z * Math.cos(tilt));
        if (previous) {
          const norm = depthFactor(point.z, ringRadius);
          ctx.globalAlpha = lineAlpha * (0.3 + norm * 0.7);
          ctx.strokeStyle = color;
          ctx.lineWidth = 0.8 + norm * 0.7;
          ctx.beginPath();
          ctx.moveTo(previous.x, previous.y);
          ctx.lineTo(point.x, point.y);
          ctx.stroke();
        }
        previous = point;
      }
    };

    RINGS.forEach((ring) => {
      const ringRadius = size * ring.radius;
      const color = ring.highlight ? accent2 : accent;
      drawRing(ringRadius, ring.tilt, instance.yaw * ring.spin + ring.phase, ring.alpha, color);

      // Titik kecil di jalur cincin yang sama — memberi kesan mesin hidup.
      const angle = instance.yaw * ring.dotSpin + ring.dotPhase;
      const x = Math.cos(angle) * ringRadius;
      const z = Math.sin(angle) * ringRadius;
      const point = rotate(x, -z * Math.sin(ring.tilt), z * Math.cos(ring.tilt));
      const norm = depthFactor(point.z, ringRadius);
      ctx.globalAlpha = 0.45 + norm * 0.55;
      ctx.fillStyle = color;
      ctx.beginPath();
      ctx.arc(point.x, point.y, Math.max(1, size * 0.012), 0, Math.PI * 2);
      ctx.fill();
    });

    /* Inti bercahaya di tengah prisma. */
    const pulse = 0.5 + Math.sin(instance.t * 0.0022) * 0.5;
    const coreRadius = size * (0.045 + pulse * 0.012);
    const halo = ctx.createRadialGradient(cx, cy, 0, cx, cy, coreRadius * 3.4);
    halo.addColorStop(0, rgba(accent2, 0.85));
    halo.addColorStop(0.35, rgba(accent, 0.32));
    halo.addColorStop(1, rgba(accent, 0));
    ctx.globalAlpha = 1;
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(cx, cy, coreRadius * 3.4, 0, Math.PI * 2);
    ctx.fill();

    ctx.fillStyle = "rgba(255, 255, 255, 0.92)";
    ctx.beginPath();
    ctx.arc(cx, cy, coreRadius * 0.4, 0, Math.PI * 2);
    ctx.fill();

    ctx.globalAlpha = 1;
  }

  /* Satu frame. elapsed 0 = gambar statis (tanpa memajukan rotasi/denyut). */
  function paint(instance, elapsed) {
    const delta = Math.min(48, elapsed || 0);
    if (delta > 0) {
      instance.yaw += delta * 0.00055;
      instance.t += delta;
    }
    draw(instance);
  }

  const instances = new Set();

  function canAnimate(instance) {
    return (
      instance.host.isConnected &&
      instance.visible &&
      !document.hidden &&
      !reduced()
    );
  }

  function start(instance) {
    if (instance.animating || !canAnimate(instance)) return;
    instance.animating = true;
    instance.last = 0;
    instance.frame = requestAnimationFrame(instance.loop);
  }

  function stop(instance) {
    if (!instance.animating) return;
    instance.animating = false;
    cancelAnimationFrame(instance.frame);
    instance.frame = 0;
  }

  function destroy(instance) {
    stop(instance);
    if (instance.resizeObserver) instance.resizeObserver.disconnect();
    if (instance.viewObserver) instance.viewObserver.disconnect();
    instances.delete(instance);
  }

  /* Hentikan loop yang tidak boleh jalan, jalankan yang boleh. */
  function syncMotion() {
    instances.forEach((instance) => {
      if (canAnimate(instance)) start(instance);
      else stop(instance);
    });
  }

  function wake(instance) {
    if (instance.animating || !instance.host.isConnected) return;
    paint(instance, 0);
    start(instance);
  }

  function mount(host) {
    if (host.dataset.logo3dMount === "1") return;
    host.dataset.logo3dMount = "1";
    host.classList.add("logo3d");

    const canvas = document.createElement("canvas");
    canvas.setAttribute("aria-hidden", "true");
    host.appendChild(canvas);

    const instance = {
      host,
      canvas,
      ctx: canvas.getContext("2d"),
      w: 0,
      h: 0,
      dpr: 1,
      yaw: 0.7,
      t: 0,
      visible: false,
      animating: false,
      frame: 0,
      last: 0,
      resizeObserver: null,
      viewObserver: null,
      loop: null,
    };

    instance.loop = (now) => {
      if (!instance.animating) return;
      if (!canAnimate(instance)) {
        stop(instance);
        return;
      }
      instance.frame = requestAnimationFrame(instance.loop);
      const elapsed = instance.last ? now - instance.last : 16;
      instance.last = now;
      paint(instance, elapsed);
    };

    const onResize = () => {
      if (!instance.animating) paint(instance, 0);
    };
    if ("ResizeObserver" in window) {
      instance.resizeObserver = new ResizeObserver(onResize);
      instance.resizeObserver.observe(host);
    } else {
      window.addEventListener("resize", onResize, { passive: true });
    }

    if ("IntersectionObserver" in window) {
      instance.viewObserver = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            instance.visible = entry.isIntersecting;
            if (instance.visible) wake(instance);
            else stop(instance);
          });
        },
        { rootMargin: "80px" },
      );
      instance.viewObserver.observe(host);
    } else {
      instance.visible = true;
    }

    instances.add(instance);
    paint(instance, 0);
    start(instance);
  }

  /* Instance yang elemennya sudah dibuang dari DOM ikut dibersihkan. */
  function prune() {
    instances.forEach((instance) => {
      if (!instance.host.isConnected) destroy(instance);
    });
  }

  function scan(scope) {
    if (scope.matches && scope.matches("[data-logo3d]")) mount(scope);
    scope.querySelectorAll("[data-logo3d]").forEach(mount);
  }

  function refresh() {
    themeColors = readColors();
    instances.forEach((instance) => {
      if (!instance.animating) paint(instance, 0);
    });
  }

  function bind() {
    scan(document);

    // Halaman SPA dirender ulang: buang instance lama, pasang slot yang baru.
    const view = document.getElementById("view");
    if (view) {
      new MutationObserver((records) => {
        let removed = false;
        records.forEach((record) => {
          if (record.removedNodes.length) removed = true;
          record.addedNodes.forEach((node) => {
            if (node.nodeType === 1) scan(node);
          });
        });
        if (removed) prune();
      }).observe(view, { childList: true, subtree: true });
    }

    // Tema/font berubah → warna logo ikut; perubahan kelas → cek izin animasi.
    new MutationObserver((records) => {
      if (records.some((record) => record.attributeName !== "class")) refresh();
      syncMotion();
    }).observe(root, {
      attributes: true,
      attributeFilter: ["data-theme", "data-font", "class"],
    });

    document.addEventListener("visibilitychange", syncMotion);

    reduceQuery.addEventListener("change", syncMotion);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bind);
  } else {
    bind();
  }
})();
