(() => {
  const form = document.querySelector("[data-filters]");

  // Vichujio vitupu visijaze anwani ya ukurasa.
  form.addEventListener("submit", () => {
    for (const field of form.elements) field.disabled = !field.value;
  });
  form.addEventListener("change", (event) => {
    if (event.target.matches("select")) form.requestSubmit();
  });
  // Mteja akibonyeza "back", browser inarudisha ukurasa huu huu.
  addEventListener("pageshow", () => {
    for (const field of form.elements) field.disabled = false;
  });
})();
