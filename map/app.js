"use strict";

// Discreet street map from OpenFreeMap: no key, and it also works from file://.
const STREETS_STYLE = "https://tiles.openfreemap.org/styles/positron";
const COLORS = ["#fef0d9", "#fdcc8a", "#fc8d59", "#e34a33", "#b30000"];
const FIELDS = ["households", "residents", "median_income_heads_with_income",
                "children_0_9", "people_60_plus"];

let language = navigator.language.toLowerCase().startsWith("pt") ? "pt" : "en";
let selected = null;          // properties of the clicked tract
let streets = "loading";      // loading | on | off | unavailable
let streetLayers = [];

const $ = (query) => document.querySelector(query);
const text = (key) => window.I18N[language][key];

function bounds(collection) {
  const box = new maplibregl.LngLatBounds();
  const walk = (c) => (typeof c[0] === "number" ? box.extend(c) : c.forEach(walk));
  collection.features.forEach((f) => walk(f.geometry.coordinates));
  return box;
}

// The map starts with no external source, so the tracts show up even offline.
const map = new maplibregl.Map({
  container: "map",
  style: { version: 8, sources: {}, layers: [
    { id: "background", type: "background", paint: { "background-color": "#eef1f3" } },
  ] },
  bounds: bounds(window.TRACTS),
  fitBoundsOptions: { padding: 20 },
  attributionControl: false,  // credits are in the footer, in both languages
  dragRotate: false,
});
map.touchZoomRotate.disableRotation();

function hatch() {
  const canvas = document.createElement("canvas");
  canvas.width = canvas.height = 8;
  const pen = canvas.getContext("2d");
  pen.fillStyle = "#e4e4e4";
  pen.fillRect(0, 0, 8, 8);
  pen.strokeStyle = "#aaa";
  pen.lineWidth = 2;
  for (const x of [-8, 0, 8]) {
    pen.beginPath();
    pen.moveTo(x, 8);
    pen.lineTo(x + 8, 0);
    pen.stroke();
  }
  return pen.getImageData(0, 0, 8, 8);
}

function setOpacity() {
  const opacity = streets === "on" ? 0.65 : 0.95;
  map.setPaintProperty("tracts-fill", "fill-opacity", opacity);
  map.setPaintProperty("tracts-gray", "fill-opacity", opacity);
  $("#legend").style.setProperty("--fill-opacity", opacity);  // legend matches the map
}

function addTracts() {
  map.addImage("hatch", hatch());
  map.addSource("tracts", { type: "geojson", data: window.TRACTS });
  const pct = ["get", "pct_no_trees"];
  map.addLayer({ id: "tracts-fill", type: "fill", source: "tracts",
    filter: ["!=", pct, null],
    paint: { "fill-color": ["step", pct, COLORS[0], 20, COLORS[1], 40, COLORS[2],
                            60, COLORS[3], 80, COLORS[4]] } });
  map.addLayer({ id: "tracts-gray", type: "fill", source: "tracts",
    filter: ["==", pct, null], paint: { "fill-pattern": "hatch" } });
  map.addLayer({ id: "tracts-line", type: "line", source: "tracts",
    paint: { "line-color": "#555", "line-width": 0.4 } });
  map.addLayer({ id: "tracts-selected", type: "line", source: "tracts",
    filter: ["==", ["get", "tract_code"], ""],
    paint: { "line-color": "#000", "line-width": 3 } });
  setOpacity();
}

async function addStreets() {
  try {
    const response = await fetch(STREETS_STYLE);
    if (!response.ok) throw new Error(response.status);
    const style = await response.json();
    map.setGlyphs(style.glyphs);
    map.setSprite(style.sprite);
    Object.entries(style.sources).forEach(([id, source]) => map.addSource(id, source));
    for (const layer of style.layers) {
      if (layer.type === "background") continue;
      // Names (neighborhoods, streets) go above the colors; the rest below.
      map.addLayer(layer, layer.type === "symbol" ? undefined : "tracts-fill");
      streetLayers.push(layer.id);
    }
    streets = "on";
  } catch (error) {
    streets = "unavailable";
  }
  setOpacity();
  render();
}

function toggleStreets() {
  streets = streets === "on" ? "off" : "on";
  const visibility = streets === "on" ? "visible" : "none";
  streetLayers.forEach((id) => map.setLayoutProperty(id, "visibility", visibility));
  setOpacity();
  render();
}

function format(field, value) {
  if (value === null || value === undefined) return text("missing");
  const options = field === "pct_no_trees"
    ? { style: "percent", minimumFractionDigits: 1, maximumFractionDigits: 1 }
    : field === "median_income_heads_with_income"
      ? { style: "currency", currency: "BRL" }
      : {};
  return new Intl.NumberFormat(text("locale"), options)
    .format(field === "pct_no_trees" ? value / 100 : value);
}

function addRow(list, label, value) {
  const term = document.createElement("dt");
  const detail = document.createElement("dd");
  term.textContent = label;
  detail.textContent = value;
  list.append(term, detail);
}

function renderPanel() {
  $("#panel").hidden = !selected;
  $("#hint").hidden = Boolean(selected);
  if (!selected) return;
  const list = $("#panel dl");
  list.replaceChildren();
  addRow(list, text("tract"), selected.tract_code);
  addRow(list, text("neighborhood"), selected.neighborhood ?? text("neighborhood_missing"));
  if (selected.gray_reason) addRow(list, text("gray_reason"), text(selected.gray_reason));
  // Small tracts show only the neighborhood and the reason.
  if ("residents" in selected) {  // not exported for small tracts
    if (!selected.gray_reason) {
      addRow(list, text("pct_no_trees"), format("pct_no_trees", selected.pct_no_trees));
    }
    FIELDS.forEach((field) => addRow(list, text(field), format(field, selected[field])));
  }
  $("#panel .message").textContent = selected.all_with_trees ? text("all_with_trees") : "";
}

function render() {
  document.documentElement.lang = text("locale");
  document.title = text("title");
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = text(el.dataset.i18n);
  });
  $("#close").setAttribute("aria-label", text("close"));
  map.getCanvas().setAttribute("aria-label", text("title"));
  const button = $("#streets");
  button.textContent = text(`streets_${streets}`);
  button.disabled = streets === "loading" || streets === "unavailable";
  $("#credit").hidden = streets !== "on";
  renderPanel();
}

function select(properties) {
  selected = properties;
  map.setFilter("tracts-selected",
                ["==", ["get", "tract_code"], properties ? properties.tract_code : ""]);
  renderPanel();
}

// Properties come from the original data: the map drops null values on click.
const byCode = new Map(window.TRACTS.features.map((f) => [f.properties.tract_code, f.properties]));

if (window.matchMedia("(max-width: 600px)").matches) $("#legend").open = false;
$("#language").addEventListener("click", () => {
  language = language === "pt" ? "en" : "pt";
  render();
});
$("#streets").addEventListener("click", toggleStreets);
$("#close").addEventListener("click", () => select(null));
render();

map.on("load", () => {
  addTracts();
  for (const layer of ["tracts-fill", "tracts-gray"]) {
    map.on("click", layer, (e) => select(byCode.get(e.features[0].properties.tract_code)));
    map.on("mouseenter", layer, () => { map.getCanvas().style.cursor = "pointer"; });
    map.on("mouseleave", layer, () => { map.getCanvas().style.cursor = ""; });
  }
  addStreets();
  window.mapReady = true;
});
