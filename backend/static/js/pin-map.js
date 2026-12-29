// Pin iko katikati ya ramani; mtu anasogeza ramani chini yake.
(() => {
  const STREET_ZOOM = 15;

  const element = document.getElementById("pin-map");
  const status = document.getElementById("pin-map-status");
  const latitude = document.getElementById("id_latitude");
  const longitude = document.getElementById("id_longitude");
  const text = element.dataset;
  let map;

  // Ukiwa mbali pin inaweza kukosea kwa kilomita nyingi, kwa hiyo haihifadhiwi.
  function savePin() {
    const closeEnough = map.getZoom() >= STREET_ZOOM;
    const center = map.getCenter();
    latitude.value = closeEnough ? center.lat.toFixed(6) : "";
    longitude.value = closeEnough ? center.lng.toFixed(6) : "";
    status.textContent = closeEnough ? text.placed : text.zoomIn;
  }

  function start() {
    const saved = latitude.value && longitude.value && [latitude.value, longitude.value];
    map = openMap(element);
    map.on("moveend", savePin);
    if (saved) map.setView(saved, 17);
    else savePin();
  }

  // Checkout: ramani imefichwa hadi mteja aifungue, ili isile data yake bure.
  const drawer = element.closest("details");
  if (!drawer || drawer.open) start();
  else drawer.addEventListener("toggle", () => map ?? start());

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
