/* PlacePilot motion helpers (no dependencies). Safe to load on every page. */
(function () {
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce) return;

  var SELECTOR = ".page-header, .card, .role-card, .kpi-card, .phase-card, .next-action-card, .banner, .table-wrap, .grid-2 > *, .grid-3 > *, .grid-4 > *, .pp-step-row, .task-row, .interview-bubble";

  function reveal(root) {
    var nodes = root.querySelectorAll ? root.querySelectorAll(SELECTOR) : [];
    var i = 0;
    nodes.forEach(function (el) {
      if (el.dataset.ppDone) return;
      el.dataset.ppDone = "1";
      el.style.setProperty("--d", Math.min(i * 70, 700) + "ms");
      el.classList.add("pp-reveal");
      i++;
    });
  }

  function countUp(root) {
    root.querySelectorAll(".kpi-value").forEach(function (el) {
      if (el.dataset.ppCount) return;
      el.dataset.ppCount = "1";
      var m = el.textContent.trim().match(/^(\d+(?:\.\d+)?)(.*)$/);
      if (!m) return;
      var end = parseFloat(m[1]), suffix = m[2], dec = (m[1].split(".")[1] || "").length, t0 = null;
      function step(ts) {
        t0 = t0 || ts;
        var p = Math.min((ts - t0) / 900, 1), e = 1 - Math.pow(1 - p, 3);
        el.textContent = (end * e).toFixed(dec) + suffix;
        if (p < 1) requestAnimationFrame(step);
      }
      requestAnimationFrame(step);
    });
  }

  function run(root) { reveal(root); countUp(root); }

  document.addEventListener("DOMContentLoaded", function () {
    run(document.body);
    // pages render their content with JS after fetching data: animate whatever gets added
    var target = document.getElementById("page-root") || document.body;
    var timer = null;
    new MutationObserver(function () {
      clearTimeout(timer);
      timer = setTimeout(function () { run(target); }, 30);
    }).observe(target, { childList: true, subtree: true });
  });

  // button ripple
  document.addEventListener("click", function (e) {
    var btn = e.target.closest && e.target.closest(".btn");
    if (!btn || btn.disabled) return;
    var r = btn.getBoundingClientRect(), size = Math.max(r.width, r.height);
    var s = document.createElement("span");
    s.className = "pp-ripple";
    s.style.width = s.style.height = size + "px";
    s.style.left = e.clientX - r.left - size / 2 + "px";
    s.style.top = e.clientY - r.top - size / 2 + "px";
    btn.appendChild(s);
    setTimeout(function () { s.remove(); }, 600);
  });

  // smooth page-leave on internal links
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a[href]");
    if (!a || e.defaultPrevented || e.metaKey || e.ctrlKey || e.shiftKey || a.target === "_blank") return;
    var href = a.getAttribute("href");
    if (!href || href.charAt(0) === "#" || href.indexOf("mailto:") === 0 || a.hasAttribute("download")) return;
    var url = new URL(a.href, location.href);
    if (url.origin !== location.origin || url.pathname === location.pathname && url.hash) return;
    e.preventDefault();
    document.body.classList.add("page-leaving");
    setTimeout(function () { location.href = a.href; }, 170);
  });
  window.addEventListener("pageshow", function () { document.body.classList.remove("page-leaving"); });

  // landing page: scroll reveal
  document.addEventListener("DOMContentLoaded", function () {
    var items = document.querySelectorAll(".lp-head, .lp-card, .lp-step, .lp-role, .lp-final .lp-container");
    if (!items.length || !("IntersectionObserver" in window)) { items.forEach(function (el) { el.classList.add("in"); }); return; }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
    }, { threshold: 0.15 });
    items.forEach(function (el, i) { el.classList.add("lp-reveal"); el.style.setProperty("--d", (i % 4) * 90 + "ms"); io.observe(el); });
  });
})();
