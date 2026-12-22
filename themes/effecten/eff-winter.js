/*
 * eff-winter.js: a winter layer for any dark theme.
 * Snow falls behind the page and settles on cards and buttons. With the colour variant Cloud
 * (alg-var-wolk, eigen-var-wolk) it also settles on the cloud and the globe. The mouse brushes
 * it off.
 * When:  :root { --winter: auto; }  by date (default), 1 = always, 0 = never
 *        :root { --winter-periode: "12-01 / 02-29"; }  first and last day, month-day. The
 *        default is the northern winter; "06-01 / 08-31" is the southern one.
 * Where: :root { --winter-vlakken: ".card, .btn"; }  a CSS selector; default is --eigen-gloed,
 *        or else common card and button classes. "none": only falling snow.
 * How much: :root { --eff-winter-dichtheid: 1; }  0.1 to 3 (or --eff-dichtheid for all effects).
 * Off with --eff-winter: 0 or --eff: none as well, like the other effects.
 * The date is that of the visitor. Does nothing in iframes, in print or with
 * prefers-reduced-motion, and stops in a hidden tab. Never takes a click.
 */
(function () {
  "use strict";
  if (window.__eigenWinter || window.self !== window.top) return;
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  window.__eigenWinter = true;

  var CLOUD = "M330 300C262 300 222 256 230 204C236 160 274 134 314 136C330 78 384 44 446 48" +
    "C506 52 552 90 566 142C622 138 668 176 668 224C668 268 634 300 588 300Z";
  var SURFACES = ".card, .panel, .box, .tile, .modal-content, .btn-primary, button.primary";
  var COL = 6, MAX_CAPS = 40, EDGE = 7;
  var root = document.documentElement;
  var back = layer("winter", -1), front = layer("winter-rand", 2147483000);
  if (!back.ctx || !front.ctx) return;

  var w = 0, h = 0, d = 1, on = false, selector = "", flakes = [], loose = [], caps = [];
  var known = new WeakMap(), scene = null, sceneKey = "", dirty = true, last = 0, grown = 0, scanned = 0;
  var mouse = { x: -9999, y: -9999, moved: false };

  function layer(id, z) {
    var c = document.createElement("canvas");
    c.id = "eff-" + id;
    c.setAttribute("data-cssthema-effect", id);
    // Tells algemeen.js that this canvas is not one of the app itself.
    c.setAttribute("data-cssthema-laag", z < 0 ? "achter" : "voor");
    c.setAttribute("aria-hidden", "true");
    c.style.cssText = "position:fixed;left:0;top:0;width:100%;height:100%;pointer-events:none;z-index:" + z;
    return { el: c, ctx: c.getContext("2d") };
  }

  function season(value, period) {
    if (value === "1") return true;
    if (value === "0") return false;
    var p = /^\D*(\d\d?)-(\d\d?)\D+(\d\d?)-(\d\d?)\D*$/.exec(period) || [0, 12, 1, 2, 29];
    var now = new Date(), day = (now.getMonth() + 1) * 100 + now.getDate();
    var from = p[1] * 100 + +p[2], to = p[3] * 100 + +p[4];
    // A period can run past New Year.
    return from <= to ? day >= from && day <= to : day >= from || day <= to;
  }

  function read() {
    var s = getComputedStyle(root);
    var get = function (name) { return s.getPropertyValue(name).trim(); };
    var now = get("--eff-winter") !== "0" && !/^(none|0)$/.test(get("--eff")) &&
      season(get("--winter"), get("--winter-periode"));
    var v = (get("--winter-vlakken") || get("--eigen-gloed") || SURFACES)
      .replace(/^["']|["']$/g, "");
    try {
      if (v && v !== "none") document.querySelector(v); else v = "";
    } catch (e) {
      v = "";
    }
    selector = v;
    [back.el, front.el].forEach(function (c) {
      if (!now) c.remove();
      else if (!c.isConnected && document.body) document.body.appendChild(c);
      c.style.display = "";
    });
    // The particles of eff-wolk.js make room for the snow; its light pulses stay.
    if (now && !on) root.style.setProperty("--wolk-deeltjes", "0");
    if (!now && on) root.style.removeProperty("--wolk-deeltjes");
    on = now;
    var f = parseFloat(get("--eff-winter-dichtheid") || get("--eff-dichtheid"));
    f = isFinite(f) ? Math.max(0.1, Math.min(3, f)) : 1;
    var n = Math.min(Math.round(110 * f), Math.round(w * h / 15000 * f));
    while (flakes.length < n) flakes.push(flake(Math.random() * h));
    flakes.length = n;
    drawScene();
  }

  function flake(y) {
    var near = Math.random();
    return { x: Math.random() * w, y: y, r: 0.7 + near * 1.7, v: 0.35 + near * 0.75,
      t: Math.random() * 6.3, s: 0.15 + Math.random() * 0.35, a: 0.3 + near * 0.5 };
  }

  // Snow on the drawing: the shape, minus the same shape a little lower.
  function drawScene() {
    var b = getComputedStyle(root, "::before"), size = parseFloat(b.width) || 0;
    if (b.display === "none" || !size || b.position !== "fixed") { scene = null; sceneKey = ""; return; }
    var x = w - parseFloat(b.right) - size, y = h - parseFloat(b.bottom) - size * 0.9;
    var key = [size, x, y, d].join();
    if (key === sceneKey) return;
    sceneKey = key;
    var k = size / 1000 * d, c = document.createElement("canvas"), g = c.getContext("2d");
    c.width = Math.ceil(1000 * k);
    c.height = Math.ceil(900 * k);
    var cloud = new Path2D(CLOUD), globe = new Path2D();
    globe.arc(560, 820, 428, 0, 6.3);
    [[globe, 10, 0.45], [cloud, 15, 0.92]].forEach(function (p) {
      var t = document.createElement("canvas"), q = t.getContext("2d");
      t.width = c.width;
      t.height = c.height;
      q.setTransform(k, 0, 0, k, 0, 0);
      q.fillStyle = "#eef5ff";
      q.fill(p[0]);
      q.globalCompositeOperation = "destination-out";
      q.translate(0, p[1]);
      q.fill(p[0]);
      g.globalAlpha = p[2];
      g.drawImage(t, 0, 0);
    });
    scene = { c: c, x: x, y: y, w: c.width / d, h: c.height / d };
  }

  function resize() {
    d = Math.min(1.25, window.devicePixelRatio || 1);
    w = root.clientWidth;
    h = window.innerHeight;
    [back, front].forEach(function (l) {
      l.el.width = Math.round(w * d);
      l.el.height = Math.round(h * d);
      l.ctx.setTransform(d, 0, 0, d, 0, 0);
    });
    read();
    scan();
  }

  // The elements in view that can carry snow, widest first.
  function scan() {
    caps = [];
    dirty = true;
    if (!on || !selector) return;
    var list = document.querySelectorAll(selector), i, r;
    for (i = 0; i < list.length && i < 600; i++) {
      r = list[i].getBoundingClientRect();
      if (r.width < 90 || r.height < 26 || r.top < 6 || r.top > h || r.right < 0 || r.left > w) continue;
      caps.push({ el: list[i], w: r.width });
    }
    caps.sort(function (a, b) { return b.w - a.w; });
    caps.length = Math.min(caps.length, MAX_CAPS);
    caps.forEach(function (c) {
      var n = Math.max(4, Math.ceil(c.w / COL)), old = known.get(c.el);
      if (old && old.length === n) { c.h = old; return; }
      c.h = new Float32Array(n);
      var a = Math.random() * 6, b = Math.random() * 6;
      for (var j = 0; j < n; j++) {
        c.h[j] = 0.34 + 0.12 * Math.sin(j / 7 + a) + 0.1 * Math.sin(j / 2.7 + b);
      }
      known.set(c.el, c.h);
    });
  }

  function grow() {
    caps.forEach(function (c) {
      var n = c.h.length, k, i, j;
      for (k = 0; k < n / 9; k++) {
        i = Math.floor(Math.random() * n);
        for (j = -3; j <= 3; j++) {
          if (i + j >= 0 && i + j < n) c.h[i + j] = Math.min(1, c.h[i + j] + 0.022 * (1 - Math.abs(j) / 4));
        }
      }
      // Slides from high to low, so the edge stays soft.
      for (i = 1; i < n; i++) {
        var m = (c.h[i - 1] - c.h[i]) * 0.12;
        c.h[i - 1] -= m;
        c.h[i] += m;
      }
    });
    dirty = true;
  }

  function brush(c, r) {
    if (Math.abs(mouse.y - r.top) > 14 || mouse.x < r.left || mouse.x > r.right) return;
    var i = Math.floor((mouse.x - r.left) / r.width * c.h.length), j;
    for (j = -3; j <= 3; j++) {
      if (!(c.h[i + j] > 0.12)) continue;
      if (loose.length < 60) {
        loose.push({ x: mouse.x + j * COL, y: r.top - 2, a: (Math.random() - 0.5) * 1.6, b: -Math.random() * 0.8, l: 1 });
      }
      c.h[i + j] *= 0.45;
    }
  }

  function edges() {
    var g = front.ctx;
    g.clearRect(0, 0, w, h);
    caps.forEach(function (c) {
      var r = c.el.getBoundingClientRect();
      if (r.top < 2 || r.top > h || r.width < 40) return;
      if (mouse.moved) brush(c, r);
      if (c.round === undefined) c.round = parseFloat(getComputedStyle(c.el).borderTopLeftRadius) || 0;
      var inset = Math.min(r.height / 2, 5 + c.round * 0.5);
      var from = r.left + inset, len = r.width - inset * 2, n = c.h.length, top = r.top + 1.2;
      var full = Math.min(EDGE, r.height / 6 + 1.5), parts = Math.max(2, Math.min(8, Math.round(len / 130)));
      for (var p = 0; p < parts; p++) {
        // Not where a menu, dialog or sticky bar covers this edge.
        var a = from + len * p / parts, b = from + len * (p + 1) / parts;
        var hit = document.elementFromPoint(Math.max(1, Math.min(w - 1, (a + b) / 2)), r.top + 4);
        if (!hit || !(hit === c.el || c.el.contains(hit))) continue;
        var i0 = Math.floor(n * p / parts), i1 = Math.min(n - 1, Math.ceil(n * (p + 1) / parts));
        g.beginPath();
        g.moveTo(from + len * i0 / (n - 1), top);
        for (var i = i0; i <= i1; i++) {
          var t = Math.min(i, n - 1 - i) / 3, x = from + len * i / (n - 1);
          g.lineTo(x, top - c.h[i] * full * Math.min(1, t));
        }
        g.lineTo(from + len * i1 / (n - 1), top);
        g.closePath();
        g.fillStyle = "#eef4ff";
        g.fill();
      }
    });
    loose.forEach(function (p) {
      g.fillStyle = "rgba(240,246,255," + (p.l * 0.9).toFixed(2) + ")";
      g.fillRect(p.x, p.y, 2, 2);
    });
    mouse.moved = false;
    dirty = loose.length > 0;
  }

  function draw(now) {
    requestAnimationFrame(draw);
    if (!on || document.hidden || now - last < 32) return;
    var step = Math.min(3, (now - last) / 33), g = back.ctx;
    last = now;
    if (now - scanned > 1200) { scanned = now; scan(); }
    if (now - grown > 900) { grown = now; grow(); }
    g.clearRect(0, 0, w, h);
    if (scene) g.drawImage(scene.c, scene.x, scene.y, scene.w, scene.h);
    flakes.forEach(function (f, i) {
      f.t += 0.02 * step;
      f.x += Math.sin(f.t) * f.s * step;
      f.y += f.v * step;
      if (f.y > h + 4) flakes[i] = f = flake(-4);
      g.fillStyle = "rgba(240,246,255," + f.a.toFixed(2) + ")";
      g.beginPath();
      g.arc(f.x, f.y, f.r, 0, 6.3);
      g.fill();
    });
    loose = loose.filter(function (p) {
      p.x += p.a * step;
      p.y += p.b * step;
      p.b += 0.09 * step;
      p.l -= 0.02 * step;
      return p.l > 0;
    });
    if (dirty || mouse.moved) edges();
  }

  function start() {
    resize();
    addEventListener("resize", resize);
    addEventListener("scroll", function () { if (on) edges(); }, { passive: true, capture: true });
    addEventListener("pointermove", function (e) {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
      mouse.moved = true;
    }, { passive: true });
    addEventListener("click", function () { setTimeout(scan, 60); }, { passive: true, capture: true });
    addEventListener("beforeprint", function () { back.el.style.display = front.el.style.display = "none"; });
    addEventListener("afterprint", read);
    setInterval(function () { if (!document.hidden) read(); }, 2000);
    requestAnimationFrame(draw);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
