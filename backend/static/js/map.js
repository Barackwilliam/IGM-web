// Ramani ya kawaida ya IGM; kila ukurasa wenye ramani unaanzia hapa.
const TANZANIA = [-6.3, 35];

function openMap(element, options = {}) {
  const map = L.map(element, { zoomControl: false, ...options }).setView(TANZANIA, 5);
  L.control.zoom({ position: "bottomright" }).addTo(map);
  L.tileLayer(element.dataset.tiles, {
    attribution: element.dataset.attribution,
    maxZoom: 19,
    // Django inazuia Referer kwenda nje, lakini OpenStreetMap inakataa maombi yasiyo nayo.
    referrerPolicy: "strict-origin-when-cross-origin",
  }).addTo(map);
  return map;
}

function mapIcon(className, content, size, anchor = [size / 2, size / 2]) {
  return L.divIcon({ className, html: content, iconSize: [size, size], iconAnchor: anchor });
}
