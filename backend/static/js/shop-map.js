// Pin iko katikati ya ramani; muuzaji anasogeza ramani chini yake.
(() => {
  const STREET_ZOOM = 15;
  const TANZANIA = [-6.3, 35];

  const element = document.getElementById("shop-map");
  const status = document.getElementById("shop-map-status");
  const latitude = document.getElementById("id_latitude");
  const longitude = document.getElementById("id_longitude");
  const text = element.dataset;

  const map = L.map(element, { zoomControl: false });
  L.control.zoom({ position: "bottomleft" }).addTo(map);
  L.tileLayer(text.tiles, {
    attribution: text.attribution,
    maxZoom: 19,
    // Django inazuia Referer kwenda nje, lakini OpenStreetMap inakataa maombi yasiyo nayo.
    referrerPolicy: "strict-origin-when-cross-origin",
  }).addTo(map);

  // Ukiwa mbali pin inaweza kukosea kwa kilomita nyingi, kwa hiyo haihifadhiwi.
  function savePin() {
    const closeEnough = map.getZoom() >= STREET_ZOOM;
    const center = map.getCenter();
    latitude.value = closeEnough ? center.lat.toFixed(6) : "";
    longitude.value = closeEnough ? center.lng.toFixed(6) : "";
    status.textContent = closeEnough ? text.placed : text.zoomIn;
  }

  map.on("moveend", savePin);

  if (latitude.value && longitude.value) {
    map.setView([latitude.value, longitude.value], 17);
  } else {
    map.setView(TANZANIA, 5);
  }

  document.getElementById("use-my-location").addEventListener("click", () => {
    const failed = () => (status.textContent = text.noLocation);
    if (!navigator.geolocation) return failed();
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => map.setView([coords.latitude, coords.longitude], 17),
      failed,
      { enableHighAccuracy: true, timeout: 15000 },
    );
  });
})();
