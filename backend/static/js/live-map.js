// Mzigo ulio njiani: gari linatembea kwenye ramani, na muda wa kufika unabadilika wenyewe.
(() => {
  const ASK_EVERY = 8000;
  const GLIDE = 2500;
  const TRUCK = '<svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2.5 6h11v10h-11zM13.5 9.500h4l4 3.500v3h-8z"/><circle cx="7" cy="17.500" r="1.800"/><circle cx="17" cy="17.500" r="1.800"/></svg>';
  const HOME = '<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 11l8-7 8 7v9h-5v-6H9v6H4z"/></svg>';
  const calm = matchMedia("(prefers-reduced-motion: reduce)");

  for (const box of document.querySelectorAll("[data-live]")) follow(box);

  function follow(box) {
    const part = (name) => box.querySelector(`[data-${name}]`);
    const element = part("map");
    let map, driver, road, moving;

    function open(place) {
      element.hidden = false;
      map = openMap(element, { scrollWheelZoom: false });
      driver = L.marker(place, { icon: mapIcon("map-driver", TRUCK, 44), alt: element.dataset.driverName, zIndexOffset: 1000 }).addTo(map);
      road = L.polyline([], { color: "#000eb4", weight: 5, opacity: 0.85 }).addTo(map);
      const seen = [place];
      if (element.dataset.home) {
        const home = element.dataset.home.split(",").map(Number);
        L.marker(home, { icon: mapIcon("map-pin", HOME, 38, [19, 44]), alt: element.dataset.homeName }).addTo(map);
        seen.push(home);
      }
      map.fitBounds(seen, { padding: [48, 48], maxZoom: 15 });
    }

    function glide(to) {
      cancelAnimationFrame(moving);
      const from = driver.getLatLng();
      if (calm.matches || document.hidden) return driver.setLatLng(to);
      const began = performance.now();
      const step = (now) => {
        const done = Math.min((now - began) / GLIDE, 1);
        driver.setLatLng([from.lat + (to[0] - from.lat) * done, from.lng + (to[1] - from.lng) * done]);
        if (done < 1) moving = requestAnimationFrame(step);
      };
      moving = requestAnimationFrame(step);
      if (!map.getBounds().contains(to)) map.panTo(to);
    }

    function show(news) {
      part("waiting").hidden = news.moving;
      part("times").hidden = !news.time;
      part("lost").hidden = !news.lost;
      if (!news.moving) return void (element.hidden = true);
      element.hidden = false;
      if (map) glide(news.place);
      else open(news.place);
      part("lost").textContent = news.lost;
      if (!news.time) return;
      road.setLatLngs(news.route);
      if (news.credit) map.attributionControl.addAttribution(news.credit);
      for (const name of ["time", "arrives", "away"]) part(name).textContent = news[name];
    }

    async function ask() {
      if (!document.hidden) {
        try {
          const response = await fetch(box.dataset.live);
          if (response.ok) {
            const news = await response.json();
            if (news.over) return location.reload(); // imefika: ukurasa una hatua mpya
            show(news);
          }
        } catch { /* mtandao umekatika; tutauliza tena */ }
      }
      setTimeout(ask, ASK_EVERY);
    }
    ask();
  }

  // Aliyeagiza bila pin anaiongeza kwa kitufe kimoja.
  document.querySelector("[data-home-pin]")?.addEventListener("submit", (event) => {
    const form = event.target;
    event.preventDefault();
    const failed = () => (form.querySelector("[role=status]").textContent = form.dataset.failed);
    if (!navigator.geolocation) return failed();
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      form.latitude.value = coords.latitude.toFixed(6);
      form.longitude.value = coords.longitude.toFixed(6);
      form.submit();
    }, failed, { enableHighAccuracy: true, timeout: 15000 });
  });
})();
