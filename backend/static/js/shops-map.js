// Ramani ya maduka. Mahali alipo mteja panabaki kwenye browser yake; umbali na muda vinahesabiwa hapa.
(() => {
  const TANZANIA = [-6.3, 35];
  const FARTHEST_WITH_TIME = 150; // km; zaidi ya hapo huenda kuna ziwa, bahari au ndege katikati
  const places = JSON.parse(document.getElementById("places").textContent);
  const element = document.getElementById("shops-map");
  const list = document.getElementById("shops");
  const status = document.getElementById("near-status");
  const button = document.getElementById("near-me");
  const text = element.dataset;
  const markers = new Map();
  const row = (id) => list.querySelector(`[data-shop="${id}"]`);

  const map = L.map(element, { scrollWheelZoom: false, zoomControl: false }).setView(TANZANIA, 5);
  L.control.zoom({ position: "bottomright" }).addTo(map);
  L.tileLayer(text.tiles, {
    attribution: text.attribution,
    maxZoom: 19,
    // Django inazuia Referer kwenda nje, lakini OpenStreetMap inakataa maombi yasiyo nayo.
    referrerPolicy: "strict-origin-when-cross-origin",
  }).addTo(map);

  function popup(place) {
    const box = document.createElement("div");
    if (place.photo) {
      const photo = new Image();
      photo.src = place.photo;
      photo.alt = "";
      photo.className = "h-28 w-full rounded-t-lg object-cover";
      box.append(photo);
    }
    const inside = document.createElement("div");
    inside.className = "flex flex-col gap-1 p-3";
    const line = (words, look) => {
      const p = document.createElement("p");
      p.className = look;
      p.textContent = words;
      inside.append(p);
    };
    line(place.name, "text-base font-bold");
    line(place.exact ? place.about : `${place.about}. ${text.area}`, "text-sm text-muted");
    if (place.away) line(place.away, "text-sm font-semibold text-good");
    const link = document.createElement("a");
    link.href = place.url;
    link.className = "button mt-2 min-h-10";
    link.textContent = text.open;
    inside.append(link);
    box.append(inside);
    return box;
  }

  function choose(id, { scroll }) {
    for (const [other, marker] of markers) marker.getElement()?.classList.toggle("chosen", other === id);
    for (const item of list.children) item.toggleAttribute("aria-current", item.dataset.shop === String(id));
    // Kwenye simu ramani iko juu ya orodha: kusogeza ukurasa kungeificha.
    if (scroll && matchMedia("(min-width: 1024px)").matches) row(id)?.scrollIntoView({ block: "nearest", behavior: "smooth" });
  }

  for (const place of places) {
    const letter = document.createElement("span");
    letter.textContent = place.name[0].toUpperCase();
    const at = [place.latitude, place.longitude];
    const icon = L.divIcon({
      className: place.exact ? "map-pin" : "map-pin map-area",
      html: letter,
      iconSize: [36, 36], iconAnchor: [18, 42], popupAnchor: [0, -40],
    });
    const marker = L.marker(at, { icon, title: place.name, alt: place.name }).addTo(map);
    marker.bindPopup(() => popup(place), { minWidth: 240, maxWidth: 240 });
    marker.on("click", () => choose(place.id, { scroll: true }));
    markers.set(place.id, marker);
    if (!place.exact) L.circle(at, { radius: 900, color: "#000eb4", weight: 1, fillOpacity: 0.12, interactive: false }).addTo(map);
  }
  if (places.length) {
    map.fitBounds(places.map((place) => [place.latitude, place.longitude]), { padding: [50, 50], maxZoom: 13 });
  }

  list.addEventListener("click", (event) => {
    if (!event.target.closest("[data-on-map]")) return;
    const id = Number(event.target.closest("[data-shop]").dataset.shop);
    const marker = markers.get(id);
    map.once("moveend", () => marker.openPopup());
    map.flyTo(marker.getLatLng(), 15, { duration: 0.8 });
    choose(id, { scroll: false });
    if (element.getBoundingClientRect().top < 0) element.scrollIntoView({ block: "center", behavior: "smooth" });
  });

  document.getElementById("shop-name").addEventListener("input", ({ target }) => {
    const name = target.value.trim().toLowerCase();
    let shown = 0;
    for (const item of list.children) {
      item.hidden = !item.dataset.name.includes(name);
      if (!item.hidden) shown += 1;
      const marker = markers.get(Number(item.dataset.shop));
      if (marker) item.hidden ? marker.remove() : marker.addTo(map);
    }
    document.getElementById("no-shop").hidden = shown > 0;
  });

  // Makadirio: barabara ni ndefu kuliko mstari ulionyooka, na mjini mwendo ni mdogo.
  function describe(metres) {
    const km = metres / 1000;
    const distance = `${km < 10 ? km.toFixed(1) : Math.round(km)} km`;
    if (km > FARTHEST_WITH_TIME) return distance;
    const road = km * 1.3;
    const minutes = Math.max(2, Math.round((Math.min(road, 10) / 20 + Math.max(road - 10, 0) / 50) * 60));
    const time = minutes < 60
      ? text.minutes.replace("MINUTES", minutes)
      : text.hour.replace("HOURS", Math.floor(minutes / 60)).replace("MINUTES", minutes % 60);
    return `${distance}, ${time}`;
  }

  let you;
  function moved({ coords }) {
    const here = L.latLng(coords.latitude, coords.longitude);
    for (const place of places) {
      place.metres = here.distanceTo([place.latitude, place.longitude]);
      place.away = describe(place.metres);
      row(place.id).querySelector("[data-distance]").textContent = place.away;
    }
    if (you) return void you.setLatLng(here);

    status.textContent = "";
    button.disabled = false;
    you = L.marker(here, { icon: L.divIcon({ className: "map-you", iconSize: [20, 20] }), alt: text.you, zIndexOffset: 1000 })
      .bindTooltip(text.you).addTo(map);
    // Orodha inapangwa mara moja tu, isiruke mteja akiwa anasoma.
    places.sort((a, b) => a.metres - b.metres);
    list.prepend(...places.map((place) => row(place.id)));
    const close = places.filter((place, index) => index === 0 || (index < 3 && place.metres < 50_000));
    const nearest = close.map((place) => [place.latitude, place.longitude]);
    map.flyToBounds(L.latLngBounds([here, ...nearest]), { padding: [60, 60], maxZoom: 14, duration: 1 });
  }

  let watching = false;
  function start() {
    const failed = () => {
      button.disabled = false;
      if (!you) status.textContent = status.dataset.failed;
    };
    if (!navigator.geolocation) return failed();
    if (you) return void map.flyTo(you.getLatLng(), 14);
    button.disabled = true;
    if (watching) navigator.geolocation.clearWatch(watching);
    watching = navigator.geolocation.watchPosition(moved, failed, { enableHighAccuracy: true, timeout: 15000, maximumAge: 10000 });
  }
  button.addEventListener("click", start);
  // Aliyekwisha ruhusu asiombwe kubonyeza tena.
  navigator.permissions?.query({ name: "geolocation" }).then((answer) => answer.state === "granted" && start(), () => {});
})();
