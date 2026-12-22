/*
 * eff-wolk.js: moving layer for the colour variant Cloud (alg-var-wolk, eigen-var-wolk).
 * Light pulses run over the network on the globe and rain from the cloud; particles link up
 * and follow the mouse. Colours come from the accents of the variant.
 * Off: :root { --eff-wolk: 0; }   Pulses only: :root { --wolk-deeltjes: 0; }
 * Draws at most 30 times a second, stops in a hidden tab, and does nothing in iframes or with
 * prefers-reduced-motion.
 */
(function () {
  "use strict";
  if (window.__eigenWolk || window.self !== window.top) return;
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  window.__eigenWolk = true;

  // Curves of the drawing (viewBox 1000 x 900): start, control point, end.
  var ARCS = "265,796,270,767,298,741 298,741,338,740,407,750 407,750,454,726,516,716 516,716,599,710,674,726 " +
    "674,726,689,705,697,691 697,691,764,598,791,549 168,772,146,707,181,659 181,659,194,626,242,612 " +
    "242,612,261,560,319,541 319,541,299,509,296,496 514,529,517,569,526,646 526,646,520,674,516,716 " +
    "494,418,500,448,514,529 446,424,442,447,451,511 838,588,820,641,752,728 837,540,846,556,838,588 " +
    "529,406,506,428,490,501 380,306,380,370,380,440 450,306,450,350,450,400 520,306,520,360,520,412";
  ARCS = ARCS.split(" ").map(function (s) { return s.split(",").map(Number); });

  var root = document.documentElement;
  var canvas = document.createElement("canvas");
  var ctx = canvas.getContext("2d");
  if (!ctx) return;
  canvas.id = "eff-wolk";
  canvas.setAttribute("data-cssthema-effect", "wolk");
  canvas.setAttribute("data-cssthema-laag", "achter");
  canvas.setAttribute("aria-hidden", "true");
  canvas.style.cssText = "position:fixed;left:0;top:0;width:100%;height:100%;z-index:-1;pointer-events:none";

  var w = 0, h = 0, box = null, one = "", two = "", on = true, dots = [], pulses = [];
  var mouse = { x: -9999, y: -9999 }, last = 0;

  function read() {
    var s = getComputedStyle(root);
    var get = function (name) { return s.getPropertyValue(name).trim(); };
    one = get("--eigen-accent") || get("--alg-accent") || "92,200,255";
    two = get("--eigen-accent-2") || get("--wolk-accent-2") || one;
    on = get("--eff-wolk") !== "0" && !/^(none|0)$/.test(get("--eff"));
    // Same place as html::before in the CSS; no pulses when the drawing is hidden.
    var b = getComputedStyle(root, "::before"), size = parseFloat(b.width) || 0;
    box = b.display === "none" || !size ? null
      : { k: size / 1000, x: w - parseFloat(b.right) - size, y: h - parseFloat(b.bottom) - size * 0.9 };
    var n = s.getPropertyValue("--wolk-deeltjes").trim() === "0" ? 0 : Math.min(70, Math.round(w * h / 22000));
    while (dots.length < n) {
      dots.push({ x: Math.random() * w, y: Math.random() * h, a: (Math.random() - 0.5) * 0.5, b: (Math.random() - 0.5) * 0.5 });
    }
    dots.length = n;
    if (!on) canvas.remove();
    else if (!canvas.isConnected && document.body) document.body.appendChild(canvas);
  }

  function resize() {
    var d = Math.min(1.5, window.devicePixelRatio || 1);
    w = root.clientWidth;
    h = window.innerHeight;
    canvas.width = Math.round(w * d);
    canvas.height = Math.round(h * d);
    ctx.setTransform(d, 0, 0, d, 0, 0);
    read();
  }

  function line(a, b, reach, colour, strength) {
    var x = a.x - b.x, y = a.y - b.y, q = x * x + y * y;
    if (q > reach * reach) return;
    ctx.strokeStyle = "rgba(" + colour + "," + ((1 - Math.sqrt(q) / reach) * strength).toFixed(3) + ")";
    ctx.beginPath();
    ctx.moveTo(a.x, a.y);
    ctx.lineTo(b.x, b.y);
    ctx.stroke();
  }

  function spot(x, y, r, colour, alpha) {
    ctx.fillStyle = "rgba(" + colour + "," + alpha + ")";
    ctx.beginPath();
    ctx.arc(x, y, r, 0, 6.3);
    ctx.fill();
  }

  function draw(now) {
    requestAnimationFrame(draw);
    if (document.hidden || now - last < 32) return;
    var step = Math.min(3, (now - last) / 33), i, j, p, q;
    last = now;
    ctx.clearRect(0, 0, w, h);
    if (!on) return;
    ctx.lineWidth = 1;
    for (i = 0; i < dots.length; i++) {
      p = dots[i];
      var x = p.x - mouse.x, y = p.y - mouse.y, far = Math.sqrt(x * x + y * y);
      if (far < 90 && far > 1) { p.x += x / far * step; p.y += y / far * step; }
      p.x = (p.x + p.a * step + w) % w;
      p.y = (p.y + p.b * step + h) % h;
      for (j = 0; j < i; j++) line(p, dots[j], 120, two, 0.22);
      line(p, mouse, 180, one, 0.55);
      spot(p.x, p.y, 1.6, one, 0.6);
    }
    if (!box) return;
    if (pulses.length < 9 && Math.random() < 0.09 * step) {
      pulses.push({ c: ARCS[Math.floor(Math.random() * ARCS.length)], t: 0 });
    }
    pulses = pulses.filter(function (u) { return u.t <= 1; });
    pulses.forEach(function (u) {
      for (i = 0; i < 7; i++) {
        var t = u.t - i * 0.03, m = 1 - t;
        if (t < 0) break;
        q = u.c;
        spot(box.x + box.k * (m * m * q[0] + 2 * m * t * q[2] + t * t * q[4]),
          box.y + box.k * (m * m * q[1] + 2 * m * t * q[3] + t * t * q[5]),
          i ? 2.4 - i * 0.25 : 3, i ? one : "255,255,255", i ? 0.6 - i * 0.08 : 0.95);
        if (!i) spot(box.x + box.k * (m * m * q[0] + 2 * m * t * q[2] + t * t * q[4]),
          box.y + box.k * (m * m * q[1] + 2 * m * t * q[3] + t * t * q[5]), 9, one, 0.2);
      }
      u.t += 0.022 * step;
    });
  }

  function start() {
    resize();
    addEventListener("resize", resize);
    addEventListener("pointermove", function (e) { mouse.x = e.clientX; mouse.y = e.clientY; }, { passive: true });
    root.addEventListener("pointerleave", function () { mouse.x = mouse.y = -9999; });
    setInterval(function () { if (!document.hidden) read(); }, 2000);
    requestAnimationFrame(draw);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
