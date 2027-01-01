// Home page: genre filter, search, page size (20/50/100) and pages; PWA registration.
(function () {
  var grid = document.getElementById("grid");
  if (grid) {
    var cards = Array.prototype.slice.call(grid.querySelectorAll(".card"));
    var chips = document.querySelectorAll(".chip");
    var search = document.getElementById("q");
    var empty = document.getElementById("empty");
    var sizeSel = document.getElementById("size");
    var pager = document.getElementById("pager");
    var count = document.getElementById("count");
    var SIZES = ["20", "50", "100"];
    var params = new URLSearchParams(location.search);
    var genre = "全部";
    var saved = null;
    try { saved = localStorage.getItem("pageSize"); } catch (e) {}
    var size = SIZES.indexOf(params.get("size")) !== -1 ? params.get("size")
             : SIZES.indexOf(saved) !== -1 ? saved : "20";
    var page = Math.max(1, parseInt(params.get("page"), 10) || 1);
    sizeSel.value = size;

    function remember() {
      var p = new URLSearchParams(location.search);
      if (page > 1) p.set("page", page); else p.delete("page");
      if (size !== "20") p.set("size", size); else p.delete("size");
      var qs = p.toString();
      history.replaceState(null, "", location.pathname + (qs ? "?" + qs : "") + location.hash);
    }

    function button(label, target, on, disabled, aria) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = label;
      if (aria) b.setAttribute("aria-label", aria);
      if (on) { b.className = "on"; b.setAttribute("aria-current", "page"); }
      b.disabled = !!disabled;
      b.addEventListener("click", function () {
        page = target;
        apply();
        grid.scrollIntoView({ behavior: "smooth", block: "start" });
      });
      return b;
    }

    function drawPager(pages) {
      pager.innerHTML = "";
      if (pages <= 1) return;
      pager.appendChild(button("‹", page - 1, false, page === 1, "上一頁"));
      var last = 0;
      for (var i = 1; i <= pages; i++) {
        if (i === 1 || i === pages || Math.abs(i - page) <= 1) {
          if (i - last === 2) {  // a gap of one page: show the page, not "…"
            pager.appendChild(button(String(last + 1), last + 1, false, false, "第 " + (last + 1) + " 頁"));
          } else if (i - last > 2) {
            var g = document.createElement("span");
            g.className = "gap";
            g.textContent = "…";
            pager.appendChild(g);
          }
          pager.appendChild(button(String(i), i, i === page, false, "第 " + i + " 頁"));
          last = i;
        }
      }
      pager.appendChild(button("›", page + 1, false, page === pages, "下一頁"));
    }

    function apply() {
      var q = (search.value || "").trim().toLowerCase();
      var match = cards.filter(function (c) {
        return (genre === "全部" || c.dataset.genre === genre) && (!q || c.dataset.text.indexOf(q) !== -1);
      });
      var per = parseInt(size, 10);
      var pages = Math.max(1, Math.ceil(match.length / per));
      if (page > pages) page = pages;
      var from = (page - 1) * per, to = from + per;
      cards.forEach(function (c) { c.style.display = "none"; });
      match.slice(from, to).forEach(function (c) { c.style.display = ""; });
      empty.style.display = match.length ? "none" : "";
      count.textContent = match.length
        ? "共 " + match.length + " 個遊戲・顯示第 " + (from + 1) + "–" + Math.min(to, match.length) + " 個"
        : "";
      drawPager(pages);
      remember();
    }

    chips.forEach(function (ch) {
      ch.addEventListener("click", function () {
        chips.forEach(function (x) { x.classList.remove("on"); });
        ch.classList.add("on");
        genre = ch.dataset.genre;
        page = 1;
        apply();
      });
    });
    search.addEventListener("input", function () { page = 1; apply(); });
    sizeSel.addEventListener("change", function () {
      size = sizeSel.value;
      try { localStorage.setItem("pageSize", size); } catch (e) {}
      page = 1;
      apply();
    });
    apply();
  }
  if ("serviceWorker" in navigator) {
    var base = document.documentElement.dataset.base || "/";
    navigator.serviceWorker.register(base + "sw.js").catch(function () {});
  }
})();

// Bookmarks: kept only in this browser (localStorage), no login and no cookies.
// Game pages have a "☆ 收藏" button; /saved/ lists what was saved; the nav shows a count.
(function () {
  var KEY = "bookmarks";
  function load() {
    try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; }
  }
  function store(list) {
    try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {}
    showCount(list);
  }
  function showCount(list) {
    var els = document.querySelectorAll(".bm-count");
    for (var i = 0; i < els.length; i++) {
      els[i].textContent = list.length ? " " + list.length : "";
      els[i].hidden = !list.length;
    }
  }
  function has(list, slug) {
    for (var i = 0; i < list.length; i++) if (list[i].slug === slug) return true;
    return false;
  }
  showCount(load());

  var btn = document.querySelector(".bm");
  if (btn) {
    var game = JSON.parse(btn.getAttribute("data-bm"));
    var paint = function () {
      var on = has(load(), game.slug);
      btn.textContent = on ? "★ 已收藏" : "☆ 收藏";
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      btn.classList.toggle("on", on);
    };
    btn.addEventListener("click", function () {
      var list = load().filter(function (g) { return g.slug !== game.slug; });
      if (list.length === load().length) { game.saved = Date.now(); list.unshift(game); }
      store(list);
      paint();
    });
    paint();
  }

  var grid = document.getElementById("saved-grid");
  if (grid) {
    var logo = document.querySelector(".logo");
    var base = (logo && logo.getAttribute("href")) || "/";
    var render = function () {
      var list = load();
      grid.innerHTML = "";
      document.getElementById("saved-empty").hidden = list.length > 0;
      list.forEach(function (g) {
        var a = document.createElement("a");
        a.className = "card";
        a.href = base + "r/" + encodeURIComponent(g.slug) + "/";
        var cover = document.createElement("div");
        cover.className = "cover";
        cover.style.backgroundImage = g.image ? "url('" + g.image.replace(/'/g, "%27") + "')"
                                              : "linear-gradient(135deg,#ff5d73,#6ad7ff)";
        var body = document.createElement("div");
        body.className = "body";
        var h = document.createElement("h3"); h.textContent = g.title;
        var p = document.createElement("p"); p.textContent = g.one_liner;
        var meta = document.createElement("div"); meta.className = "meta";
        var tag = document.createElement("span"); tag.className = "tag"; tag.textContent = g.genre;
        meta.appendChild(tag);
        if (g.personal) {
          var ps = document.createElement("span"); ps.className = "personal"; ps.textContent = "個人網站";
          meta.appendChild(ps);
        }
        var rm = document.createElement("button");
        rm.type = "button"; rm.className = "unsave"; rm.textContent = "移除";
        rm.setAttribute("aria-label", "從收藏移除 " + g.title);
        rm.addEventListener("click", function (ev) {
          ev.preventDefault();
          store(load().filter(function (x) { return x.slug !== g.slug; }));
          render();
        });
        meta.appendChild(rm);
        body.appendChild(h); body.appendChild(p); body.appendChild(meta);
        a.appendChild(cover); a.appendChild(body);
        grid.appendChild(a);
      });
    };
    render();
  }
})();
