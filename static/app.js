// Genre filter + search on the home page, and PWA registration.
(function () {
  var grid = document.getElementById("grid");
  if (grid) {
    var cards = Array.prototype.slice.call(grid.querySelectorAll(".card"));
    var chips = document.querySelectorAll(".chip");
    var search = document.getElementById("q");
    var empty = document.getElementById("empty");
    var genre = "全部";
    function apply() {
      var q = (search.value || "").trim().toLowerCase();
      var shown = 0;
      cards.forEach(function (c) {
        var okG = genre === "全部" || c.dataset.genre === genre;
        var okQ = !q || c.dataset.text.indexOf(q) !== -1;
        c.style.display = okG && okQ ? "" : "none";
        if (okG && okQ) shown++;
      });
      empty.style.display = shown ? "none" : "";
    }
    chips.forEach(function (ch) {
      ch.addEventListener("click", function () {
        chips.forEach(function (x) { x.classList.remove("on"); });
        ch.classList.add("on");
        genre = ch.dataset.genre;
        apply();
      });
    });
    search.addEventListener("input", apply);
  }
  if ("serviceWorker" in navigator) {
    var base = document.documentElement.dataset.base || "/";
    navigator.serviceWorker.register(base + "sw.js").catch(function () {});
  }
})();
