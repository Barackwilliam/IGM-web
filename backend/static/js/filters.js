(() => {
  const form = document.querySelector("[data-filters]");

  // Vichujio vitupu visijaze anwani ya ukurasa.
  form.addEventListener("submit", () => {
    for (const field of form.elements) field.disabled = !field.value;
  });
  // Kichujio cha kupanga kiko nje ya fomu, kwa hiyo tunasikiliza ukurasa mzima.
  document.addEventListener("change", ({ target }) => {
    if (target.form === form && target.matches("select")) form.requestSubmit();
  });
  // Mteja akibonyeza "back", browser inarudisha ukurasa huu huu.
  addEventListener("pageshow", () => {
    for (const field of form.elements) field.disabled = false;
  });
})();
