(() => {
  const price = document.querySelector("[data-price-shown]");
  const outOfStock = document.querySelector("[data-out-of-stock]");

  document.addEventListener("change", ({ target }) => {
    if (target.name !== "option") return;
    price.textContent = target.dataset.price;
    outOfStock.hidden = target.dataset.stock !== "0";
  });
})();
