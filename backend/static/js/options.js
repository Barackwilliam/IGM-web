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
})();
