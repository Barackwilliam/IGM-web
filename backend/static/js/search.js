// Mapendekezo chini ya boksi la kutafuta. Utafutaji wa mwisho unabaki kwenye browser ya mteja tu.
(() => {
  const input = document.querySelector("[role=search] input[type=search]");
  if (!input) return;
  const url = document.body.dataset.suggest;
  const words = input.dataset;
  const panel = document.createElement("div");
  panel.className = "suggestions";
  panel.hidden = true;
  input.closest("[role=search]").append(panel);
  input.autocomplete = "off";

  const answers = new Map();
  let waiting;

  const recent = () => {
    try { return JSON.parse(localStorage.getItem("searches")) ?? []; } catch { return []; }
  };

  function remember(text) {
    if (!text) return;
    try { localStorage.setItem("searches", JSON.stringify([text, ...recent().filter((old) => old !== text)].slice(0, 5))); } catch { /* storage imefungwa */ }
  }

  function showRecent() {
    const links = recent().map((text) => {
      const link = document.createElement("a");
      link.className = "suggestion";
      link.href = `${words.results}?q=${encodeURIComponent(text)}`;
      link.textContent = text;
      return link;
    });
    const title = document.createElement("p");
    title.className = "px-3 pt-2 pb-1 text-sm text-muted";
    title.textContent = words.recent;
    panel.replaceChildren(title, ...links);
    panel.hidden = !links.length;
  }

  async function suggest() {
    const text = input.value.trim();
    if (!text) return showRecent();
    if (text.length < 2) return void (panel.hidden = true);
    if (!answers.has(text)) {
      const response = await fetch(`${url}?q=${encodeURIComponent(text)}`).catch(() => null);
      if (!response?.ok) return;
      answers.set(text, await response.text());
    }
    // Jibu lililochelewa lisifute la maneno mapya.
    if (text !== input.value.trim() || document.activeElement !== input) return;
    panel.innerHTML = answers.get(text);
    panel.hidden = false;
  }

  input.addEventListener("input", () => {
    clearTimeout(waiting);
    waiting = setTimeout(suggest, 180);
  });
  input.addEventListener("focus", suggest);
  input.form.addEventListener("submit", () => remember(input.value.trim()));

  const box = input.closest("[role=search]");
  box.addEventListener("keydown", (event) => {
    if (event.key === "Escape") return void (panel.hidden = true);
    if (panel.hidden || !["ArrowDown", "ArrowUp"].includes(event.key)) return;
    event.preventDefault();
    const stops = [input, ...panel.querySelectorAll("a")];
    const step = event.key === "ArrowDown" ? 1 : -1;
    stops[(stops.indexOf(document.activeElement) + step + stops.length) % stops.length].focus();
  });
  document.addEventListener("pointerdown", (event) => {
    if (!box.contains(event.target)) panel.hidden = true;
  });
  box.addEventListener("focusout", (event) => {
    if (event.relatedTarget && !box.contains(event.relatedTarget)) panel.hidden = true;
  });
})();
