(function () {
  const root = document.documentElement;
  let t; try { t = localStorage.getItem("theme"); } catch (e) {}
  root.dataset.theme = t || (matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark");
  document.addEventListener("DOMContentLoaded", () => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "theme-toggle";
    const paint = () => { const d = root.dataset.theme === "dark"; b.textContent = d ? "☀️" : "🌙"; b.setAttribute("aria-label", d ? "Use light theme" : "Use dark theme"); };
    b.onclick = () => { root.dataset.theme = root.dataset.theme === "dark" ? "light" : "dark"; try { localStorage.setItem("theme", root.dataset.theme); } catch (e) {} paint(); };
    paint();
    const nav = document.querySelector(".top-nav-actions");
    if (nav) nav.prepend(b); else { b.classList.add("floating"); document.body.append(b); }
  });
})();
