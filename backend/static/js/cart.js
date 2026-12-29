// Kuweka kwenye cart bila kuondoka kwenye ukurasa. Bila JavaScript, fomu inafungua cart.
(() => {
  const SHOWN_FOR = 5000;
  const box = document.getElementById("toasts");
  const calm = matchMedia("(prefers-reduced-motion: reduce)");

  function show(toast) {
    box.replaceChildren(toast);
    const time = toast.querySelector("[data-time]").animate([{ scale: "1 1" }, { scale: "0 1" }], { duration: SHOWN_FOR, fill: "forwards" });
    const close = () => toast.remove();
    time.finished.then(close, () => {});
    toast.querySelector("[data-close]").addEventListener("click", close);
    // Anayesoma au kuelekea kwenye kitufe asinyang'anywe.
    for (const [start, end] of [["mouseenter", "mouseleave"], ["focusin", "focusout"]]) {
      toast.addEventListener(start, () => time.pause());
      toast.addEventListener(end, () => time.play());
    }
  }

  function flyToCart(photo) {
    const cart = [...document.querySelectorAll("[data-cart-icon]")].find((icon) => icon.checkVisibility());
    if (!photo || !cart || calm.matches) return;
    const from = photo.getBoundingClientRect();
    const to = cart.getBoundingClientRect();
    const copy = photo.cloneNode();
    copy.removeAttribute("class");
    Object.assign(copy.style, {
      position: "fixed", zIndex: 60, left: `${from.left}px`, top: `${from.top}px`,
      width: `${from.width}px`, height: `${from.height}px`, objectFit: "cover", borderRadius: "10px", pointerEvents: "none",
    });
    document.body.append(copy);
    const x = to.left + to.width / 2 - (from.left + from.width / 2);
    const y = to.top + to.height / 2 - (from.top + from.height / 2);
    const size = 24 / from.width;
    copy.animate(
      [{ opacity: 0.95 }, { translate: `${x}px ${y}px`, scale: size, opacity: 0.4 }],
      { duration: 550, easing: "cubic-bezier(.5,-.1,.7,1)" },
    ).finished.finally(() => copy.remove());
  }

  function photoOf(form) {
    return form.closest("li")?.querySelector("img") ?? document.querySelector("[data-gallery] img");
  }

  document.addEventListener("submit", async (event) => {
    const form = event.target;
    if (!form.matches("[data-add-to-cart]")) return;
    event.preventDefault();
    const button = form.querySelector("button");
    const data = new FormData(form);
    button.disabled = true;
    try {
      const response = await fetch(form.action, { method: "POST", body: data, headers: { "HX-Request": "true" } });
      if (!response.ok) throw new Error(response.status);
      const answer = document.createElement("template");
      answer.innerHTML = await response.text();
      const icon = answer.content.querySelector("[data-cart-icon]");
      if (icon) {
        flyToCart(photoOf(form));
        for (const old of document.querySelectorAll("[data-cart-icon]")) {
          const fresh = icon.cloneNode(true);
          fresh.classList.add("cart-bump");
          old.replaceWith(fresh);
        }
      }
      show(answer.content.querySelector(".toast"));
    } catch {
      form.submit(); // mtandao umekatika au session imeisha: njia ya kawaida ionyeshe tatizo
    } finally {
      button.disabled = false;
    }
  });
})();
