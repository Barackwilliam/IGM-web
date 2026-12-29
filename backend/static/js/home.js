// Picha kuu zinabadilishana zenyewe. Kitufe cha kusimamisha kinasimamisha kila kinachotembea.
(() => {
  const SHOWN_FOR = 6000;
  const hero = document.querySelector("[data-hero]");
  const slides = [...hero.querySelectorAll("[data-slide]")];
  const buttons = [...hero.querySelectorAll("[data-show]")];
  const pause = hero.querySelector("[data-pause]");
  const root = document.documentElement;
  let shown = 0;
  let timer;

  function show(index) {
    shown = index;
    slides.forEach((slide, i) => {
      slide.toggleAttribute("data-on", i === index);
      slide.inert = i !== index;
    });
    buttons.forEach((button, i) => button.toggleAttribute("aria-current", i === index));
    plan();
  }

  function plan() {
    clearTimeout(timer);
    if (!root.hasAttribute("data-still") && !document.hidden) {
      timer = setTimeout(() => show((shown + 1) % slides.length), SHOWN_FOR);
    }
  }

  function setStill(still) {
    root.toggleAttribute("data-still", still);
    pause.setAttribute("aria-pressed", still);
    plan();
  }

  for (const button of buttons) button.addEventListener("click", () => show(Number(button.dataset.show)));
  pause.addEventListener("click", () => setStill(!root.hasAttribute("data-still")));
  document.addEventListener("visibilitychange", plan);

  // Kutelezesha kwa kidole.
  let startX = 0;
  hero.addEventListener("touchstart", (event) => (startX = event.touches[0].clientX), { passive: true });
  hero.addEventListener("touchend", (event) => {
    const moved = event.changedTouches[0].clientX - startX;
    if (Math.abs(moved) > 50) show((shown + (moved < 0 ? 1 : -1) + slides.length) % slides.length);
  }, { passive: true });

  function start() {
    // Picha za slide zinazofuata zinapakuliwa baada ya ukurasa kuonekana.
    for (const photo of hero.querySelectorAll("img[data-src]")) photo.src = photo.dataset.src;
    hero.setAttribute("data-ready", "");
    setStill(matchMedia("(prefers-reduced-motion: reduce)").matches);
  }
  if (document.readyState === "complete") start();
  else addEventListener("load", start);
})();
