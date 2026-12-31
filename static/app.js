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
