(() => {
  const form = document.getElementById("product-form");
  const connectionError = document.getElementById("connection-error");

  // Bidhaa nyingi hazina size wala rangi, kwa hiyo zinafichwa hadi zihitajike.
  function hideEmptyVariations() {
    const rows = form.querySelectorAll("[data-option]");
    const first = form.querySelector("[data-variation]");
    const filled = [...first.querySelectorAll("input")].some((input) => input.value);
    first.hidden = rows.length === 1 && !filled;
  }

  function addOption(box) {
    const first = box.querySelector("[data-variation]");
    if (first.hidden) {
      first.hidden = false;
      first.querySelector("input").focus();
      return;
    }
    const total = box.querySelector("[name=options-TOTAL_FORMS]");
    const row = document.createElement("template");
    row.innerHTML = box.querySelector("template").innerHTML.replaceAll("__prefix__", total.value);
    total.value = Number(total.value) + 1;
    const added = row.content.querySelector("[data-option]");
    [...box.querySelectorAll("[data-option]")].at(-1).after(added);
    added.querySelector("input").focus();
  }

  function addAnswers(box) {
    const description = form.querySelector("[name=description]");
    for (const answer of box.querySelectorAll("[data-answer]")) {
      if (!answer.value.trim()) continue;
      const question = answer.closest("label").textContent.trim();
      description.value = `${description.value.trimEnd()}\n${question} ${answer.value.trim()}`;
      answer.closest("label").remove();
    }
    if (!box.querySelector("[data-answer]")) box.remove();
  }

  form.addEventListener("click", ({ target }) => {
    if (target.closest("[data-add-option]")) addOption(target.closest("[data-options]"));
    if (target.closest("[data-remove-option]")) target.closest("[data-option]").remove();
    if (target.closest("[data-add-answers]")) addAnswers(target.closest("[data-questions]"));
  });

  form.addEventListener("htmx:beforeRequest", () => (connectionError.hidden = true));
  for (const problem of ["htmx:sendError", "htmx:responseError"]) {
    form.addEventListener(problem, () => (connectionError.hidden = false));
  }
  form.addEventListener("htmx:afterSwap", hideEmptyVariations);
  hideEmptyVariations();
})();
