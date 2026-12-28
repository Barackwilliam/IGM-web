// Ramani ya maduka. Mahali alipo mteja panabaki kwenye browser yake; umbali unahesabiwa hapa.
(() => {
  const TANZANIA = [-6.3, 35];
  const places = JSON.parse(document.getElementById("places").textContent);
  const element = document.getElementById("shops-map");
  const list = document.getElementById("shops");
  const status = document.getElementById("near-status");
  const text = element.dataset;

  const map = L.map(element, { scrollWheelZoom: false }).setView(TANZANIA, 5);
  L.tileLayer(text.tiles, {
    attribution: text.attribution,
    maxZoom: 19,
    // Django inazuia Referer kwenda nje, lakini OpenStreetMap inakataa maombi yasiyo nayo.
    referrerPolicy: "strict-origin-when-cross-origin",
  }).addTo(map);

  function label(place) {
    const link = document.createElement("a");
    link.href = place.url;
    link.textContent = place.name;
    if (place.exact) return link;
    const box = document.createElement("div");
    box.append(link, document.createElement("br"), text.area);
    return box;
  }

  for (const place of places) {
    const at = [place.latitude, place.longitude];
    const dot = place.exact
      ? { radius: 9, color: "#fff", weight: 3, fillColor: "#000eb4", fillOpacity: 1 }
      : { radius: 9, color: "#000eb4", weight: 3, fillColor: "#fff", fillOpacity: 1 };
    L.circleMarker(at, dot).bindPopup(label(place)).addTo(map);
    if (!place.exact) L.circle(at, { radius: 900, color: "#000eb4", weight: 1, fillOpacity: 0.12, interactive: false }).addTo(map);
  }
  if (places.length) {
    map.fitBounds(places.map((place) => [place.latitude, place.longitude]), { padding: [40, 40], maxZoom: 13 });
  }

  function sortByDistance(here) {
    const far = new Map(places.map((place) => [place.id, here.distanceTo([place.latitude, place.longitude])]));
    const cards = [...list.children];
    const distance = (card) => far.get(Number(card.dataset.shop)) ?? Infinity;
    for (const card of cards) {
      if (!card.dataset.shop) continue;
      const km = distance(card) / 1000;
      card.querySelector("[data-distance]").textContent = `${km < 10 ? km.toFixed(1) : Math.round(km)} km`;
    }
    list.append(...cards.sort((a, b) => distance(a) - distance(b)));
  }

  document.getElementById("near-me").addEventListener("click", () => {
    const failed = () => (status.textContent = status.dataset.failed);
    if (!navigator.geolocation) return failed();
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => {
        status.textContent = "";
        const here = L.latLng(coords.latitude, coords.longitude);
        L.circleMarker(here, { radius: 8, color: "#11142a", weight: 3, fillColor: "#fdd401", fillOpacity: 1 })
          .bindPopup(text.you).addTo(map);
        map.setView(here, 12);
        if (list) sortByDistance(here);
      },
      failed,
      { timeout: 15000 },
    );
  });
})();
