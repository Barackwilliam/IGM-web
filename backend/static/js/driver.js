// Simu ya mtu wa delivery: inatuma mahali alipo akianza, hadi asimamishe au mzigo ufike.
(() => {
  const SEND_EVERY = 8000;
  const panel = document.querySelector("[data-driver]");
  const text = panel.dataset;
  const status = panel.querySelector("[data-status]");
  const start = panel.querySelector("[data-start]");
  const end = panel.querySelector("[data-end]");
  const token = panel.querySelector("[name=csrfmiddlewaretoken]").value;

  let watch = null;
  let timer = null;
  let screen = null;
  let place = null;

  function say(words, live = false) {
    const dot = document.createElement("span");
    dot.className = "live-dot";
    status.replaceChildren(...(live ? [dot] : []), words);
  }

  const post = (url, data = {}) =>
    fetch(url, { method: "POST", headers: { "X-CSRFToken": token }, body: new URLSearchParams(data), keepalive: true });

  async function send() {
    if (!place) return;
    try {
      const response = await post(text.here, { latitude: place[0].toFixed(6), longitude: place[1].toFixed(6) });
      if (response.status === 410) return location.reload(); // mzigo umefika
      if (timer && response.ok) say(text.shared, true);
    } catch {
      if (timer) say(text.offline);
    }
  }

  // Skrini ikizima browser inaacha kutuma.
  async function keepAwake() {
    try { screen = await navigator.wakeLock?.request("screen"); } catch { /* betri ndogo au simu ya zamani */ }
  }

  function sharing(on) {
    start.hidden = on;
    end.hidden = !on;
    clearInterval(timer);
    timer = on ? setInterval(send, SEND_EVERY) : null;
    if (on) return void keepAwake();
    if (watch !== null) navigator.geolocation.clearWatch(watch);
    watch = place = null;
    screen?.release();
  }

  start.addEventListener("click", () => {
    if (!navigator.geolocation) return say(text.refused);
    say(text.starting);
    sharing(true);
    watch = navigator.geolocation.watchPosition(
      ({ coords }) => {
        const first = !place;
        place = [coords.latitude, coords.longitude];
        if (first) send();
      },
      (error) => {
        // GPS kupotea kidogo si tatizo; kukataliwa ruhusa ndiyo mwisho.
        if (error.code !== error.PERMISSION_DENIED) return;
        sharing(false);
        say(text.refused);
      },
      { enableHighAccuracy: true, maximumAge: 5000 },
    );
  });

  end.addEventListener("click", async () => {
    sharing(false);
    try {
      await post(text.stop);
      say(text.stopped);
    } catch {
      say(text.offline);
    }
  });

  document.addEventListener("visibilitychange", () => {
    if (document.hidden || !timer) return;
    keepAwake();
    send();
  });

  // Dev na maonyesho tu: safari ya mfano ya kama dakika mbili.
  panel.querySelector("[data-practice]")?.addEventListener("click", () => {
    const [from, to] = [text.from, text.to].map((pair) => pair.split(",").map(Number));
    const steps = 15;
    let step = 0;
    sharing(true);
    clearInterval(timer);
    const drive = () => {
      place = from.map((start, axis) => start + ((to[axis] - start) * step) / steps);
      send();
      if (step === steps) clearInterval(timer);
      step += 1;
    };
    timer = setInterval(drive, SEND_EVERY);
    drive();
  });
})();
