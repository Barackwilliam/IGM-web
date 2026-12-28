(() => {
  const price = document.querySelector("[data-price-shown]");
  const outOfStock = document.querySelector("[data-out-of-stock]");
  const add = document.querySelector("#add-to-cart");

  document.addEventListener("change", ({ target }) => {
    if (target.name !== "option") return;
    const inStock = "inStock" in target.dataset;
    price.textContent = target.dataset.price;
    outOfStock.hidden = inStock;
    add.hidden = !inStock;
    // "It is in your cart" ilihusu chaguo la awali.
    add.querySelector("[role=status]")?.remove();
  });

  const gallery = document.querySelector("[data-gallery]");
  const buttons = [...document.querySelectorAll("[data-show-photo]")];
  for (const button of buttons) {
    button.addEventListener("click", () => {
      gallery.scrollTo({ left: gallery.clientWidth * button.dataset.showPhoto, behavior: "smooth" });
    });
  }
  // Mteja anaweza pia kutelezesha picha kwa kidole.
  gallery.addEventListener("scroll", () => {
    const shown = Math.round(gallery.scrollLeft / gallery.clientWidth);
    buttons.forEach((button, index) => button.toggleAttribute("aria-current", index === shown));
  }, { passive: true });
})();
