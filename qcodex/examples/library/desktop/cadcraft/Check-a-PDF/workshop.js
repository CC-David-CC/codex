"use strict";

const el = id => document.getElementById(id);
const one = (row, code) => row.find(pair => pair[0] === code)?.[1];
const num = (row, code, fallback = 0) => Number(one(row, code) ?? fallback);
const kind = row => one(row, 0);
const labelText = rows => rows.filter(row => kind(row) === "TEXT").map(row => one(row, 1));
const format = n => String(Number(n.toFixed(3)));
let selected = 0;
let mode = "Desktop";
let generation = 0;

function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

function points(row) {
  const list = [];
  for (const [k, v] of row) {
    if (k === 10) list.push({ x: Number(v), y: NaN, bulge: 0 });
    if (k === 20 && list.length) list.at(-1).y = Number(v);
    if (k === 42 && list.length) list.at(-1).bulge = Number(v);
  }
  return list;
}

function dimensions(rows) {
  const contours = [];
  for (const row of rows) {
    if (kind(row) !== "LWPOLYLINE" || !(num(row, 70) & 1)) continue;
    const vertices = points(row);
    if (vertices.length !== 4 || vertices.some(p => p.bulge || !Number.isFinite(p.x + p.y))) continue;
    const xs = new Set(vertices.map(p => p.x)), ys = new Set(vertices.map(p => p.y));
    if (xs.size !== 2 || ys.size !== 2) continue;
    if (new Set(vertices.map(p => [p.x, p.y].join(","))).size !== 4) continue;
    if (vertices.some((p, i) => (p.x === vertices.at(i - 1).x) === (p.y === vertices.at(i - 1).y))) continue;
    contours.push([Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys)]);
  }
  return contours[0];
}

function sizeText(size) {
  return size.map(format).join(" × ") + " mm";
}

// Accept just the small, text-based CADCraft DXFs from this workshop.
function readDrawing(text) {
  const invalid = "Choose a complete text DXF saved by CADCraft for this sample.";
  const lines = text.replace(/^\uFEFF/, "").replace(/(?:\r\n|\n|\r)$/, "").split(/\r\n|\n|\r/);
  if (lines.length % 2 || lines.length > 50000 || text.includes("\0")) throw Error(invalid);
  const pairs = [];
  for (let i = 0; i < lines.length; i += 2) {
    const code = lines[i].trim();
    if (!/^\d{1,4}$/.test(code)) throw Error(invalid);
    pairs.push([Number(code), lines[i + 1]]);
  }
  if (!pairs.length || pairs.at(-1)[0] !== 0 || pairs.at(-1)[1] !== "EOF") throw Error(invalid);
  const sections = title => pairs.reduce((out, [code, value], i) => {
    if (code === 2 && value === title && pairs[i - 1]?.[0] === 0 && pairs[i - 1][1] === "SECTION") out.push(i);
    return out;
  }, []);
  const header = sections("HEADER"), entities = sections("ENTITIES");
  if (header.length !== 1 || entities.length !== 1 || header[0] >= entities[0]) throw Error(invalid);
  const end = start => pairs.findIndex(([k, v], i) => i > start && k === 0 && v === "ENDSEC");
  const headerEnd = end(header[0]), stop = end(entities[0]);
  if (headerEnd <= header[0] || headerEnd >= entities[0] || stop <= entities[0]) throw Error(invalid);
  const units = pairs.slice(header[0], headerEnd).filter(([k, v]) => k === 9 && v === "$INSUNITS");
  const index = pairs.findIndex(([k, v]) => k === 9 && v === "$INSUNITS");
  if (units.length !== 1 || index < header[0] || pairs[index + 1]?.[0] !== 70 || Number(pairs[index + 1][1]) !== 4) {
    throw Error("Start a metric drawing in millimetres and import the sample again.");
  }
  const rows = [];
  for (const pair of pairs.slice(entities[0] + 1, stop)) {
    if (pair[0] === 0) rows.push([]);
    if (!rows.length) throw Error(invalid);
    rows.at(-1).push(pair);
  }
  return rows;
}

function compare(sample, rows) {
  const expected = sample.expected;
  if (!sample.output) throw Error("A scan should leave the folder without a new drawing.");
  const labels = labelText(rows);
  if (labels.includes("REV A") || labels.filter(t => t === sample.revision).length !== 1) {
    throw Error("Check the revision. Change only REV A to " + sample.revision + ", once, then save and reopen.");
  }
  const wanted = dimensions(expected);
  if (wanted) {
    const actual = dimensions(rows);
    if (!actual) throw Error("The rectangular outline is missing. Check the page and import the vector geometry.");
    if (actual.some((v, i) => Math.abs(v - wanted[i]) > 0.05)) {
      throw Error("The outline is " + sizeText(actual) + ". Use the 1:2 print scale to restore the part to 120 × 60 mm.");
    }
  }
  if (rows.length !== expected.length || labels.length !== labelText(expected).length) {
    throw Error("Found " + rows.length + " objects and " + labels.length + " text items. Check the page, fills and text options.");
  }
  if (labels.some((v, i) => v !== labelText(expected)[i])) {
    throw Error("Another label changed or moved in the list. Compare the text with the reference DXF.");
  }
  const fields = row => row.filter(([k]) => k !== 5 && k !== 330);
  function same([k, v], [code, value]) {
    if (k !== code) return false;
    if (v === value) return true;
    if (k < 10 || k > 59 || !v.trim() || !value.trim()) return false;
    return Math.abs(Number(v) - Number(value)) <= 1e-10;
  }
  for (let i = 0; i < rows.length; i++) {
    const a = fields(rows[i]), b = fields(expected[i]);
    if (a.length !== b.length || a.some((pair, j) => !same(pair, b[j]))) {
      throw Error("Object " + (i + 1) + " differs from the reference. Check its shape, position, layer and order in CADCraft.");
    }
  }
  const outline = wanted ? " Outline " + sizeText(dimensions(rows)) + "." : "";
  return rows.length + " objects, " + labels.length + " text items and one " + sample.revision + " label." + outline;
}

// Only verified reference coordinates drive this preview. Input files never
// become HTML, drawing instructions, requests or persistent browser state.
function draw(sample) {
  const box = el("view");
  box.replaceChildren();
  if (!sample.output) {
    const node = element("div", "");
    node.className = "empty";
    node.append(element("strong", "No drawing to save"), element("p", "This sample is a picture of a drawing. It has no editable lines or labels."));
    box.append(node);
    return;
  }
  function svg(tag, attrs) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
    return node;
  }
  const rows = sample.expected;
  const bounds = sample.id === "Notes" ? "15 -279 60 29" : sample.id === "Shelf" ? "5 -218 352 216" : "23 -211 320 203";
  const paper = svg("svg", {viewBox:bounds, role:"img", "aria-label":"Reference geometry and labels for " + sample.output});
  const path = (d, cls) => paper.append(svg("path", {d, class:cls}));
  for (const row of rows) {
    if (kind(row) === "LINE") {
      path("M" + num(row, 10) + " " + -num(row, 20) + "L" + num(row, 11) + " " + -num(row, 21), "draft stroke");
    }
    if (kind(row) !== "LWPOLYLINE") continue;
    const pts = points(row);
    let d = "M" + pts[0].x + " " + -pts[0].y;
    const count = pts.length - (num(row, 70) & 1 ? 0 : 1);
    for (let i = 0; i < count; i++) {
      const a = pts[i], b = pts[(i + 1) % pts.length];
      if (a.bulge) {
        const radius = Math.hypot(a.x - b.x, a.y - b.y) * (1 + a.bulge ** 2) / (4 * Math.abs(a.bulge));
        d += "A " + radius + " " + radius + " 0 " + Number(Math.abs(a.bulge) > 1) + " " + Number(a.bulge < 0) + " ";
      } else d += "L";
      d += b.x + " " + -b.y;
    }
    path(d, pts.some(p => p.bulge) ? "accent hole" : "accent");
  }
  for (const row of rows.filter(r => kind(r) === "TEXT")) {
    const text = svg("text", {x:num(row, 10),y:-num(row, 20), "font-size":num(row, 40) * 1.23});
    text.textContent = one(row, 1);
    if (text.textContent === sample.revision) text.setAttribute("class", "revision");
    paper.append(text);
  }
  box.append(paper);
}

function instructions() {
  const sample = lessons[selected];
  const desktop = mode === "Desktop";
  for (const button of document.querySelectorAll(".mode")) button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
  const path = sample.id + ".pdf";
  const folder = desktop ? "an empty project folder" : "Documents in WebOS Files";
  el("where").textContent = mode + " setup";
  el("setup").replaceChildren("Put " + path + " in " + folder + ". ");
  if (desktop) el("setup").append("In that folder, run ", element("code", "qcodex --app cad"), ". Use a fresh session for each sample.");
  else el("setup").append("Open a fresh QCodex session with CADCraft. Keep earlier outputs in a different folder.");
  if (desktop) el("availability").replaceChildren("Tested on Ubuntu with a matching CADCraft editor and tools. Add ", element("code", "--headless"), " to work in the background.");
  else el("availability").textContent = "Requires the WebOS CADCraft PDF tools. Tested in a release candidate. If your menu lacks PDF import, use the desktop steps.";
  el("prompt").textContent = sample[mode];
  el("getRequest").href = mode + "/" + sample.id + ".txt";
  el("copyState").textContent = "";
}

function show(index) {
  generation++;
  selected = index;
  const sample = lessons[selected];
  for (const [i, button] of Array.from(el("cases").children).entries()) button.setAttribute("aria-current", String(i === index));
  el("filename").textContent = sample.id + ".pdf";
  el("get").href = "Documents/" + sample.id + ".pdf";
  el("summary").textContent = sample.summary;
  el("viewTitle").textContent = sample.output || "Expected result";
  el("expected").hidden = !sample.output;
  if (sample.output) el("expected").href = "Expected/" + sample.output;
  else el("expected").removeAttribute("href");
  el("verify").textContent = sample.verify;
  el("drop").hidden = !sample.output;
  el("result").replaceChildren();
  el("upload").value = "";
  el("counts").replaceChildren();
  for (const [term, value] of [["Page", sample.page], ["Objects", sample.expected.length], ["Labels", labelText(sample.expected).length]]) {
    const group = element("div", "");
    group.append(element("dt", term), element("dd", String(value)));
    el("counts").append(group);
  }
  instructions();
  draw(sample);
}

async function checkFile(files) {
  const run = ++generation, sample = lessons[selected];
  if (!sample.output || !files.length) return;
  const result = el("result");
  result.className = "";
  result.textContent = "Reading the selected file…";
  try {
    if (files.length !== 1) throw Error("Check one DXF at a time.");
    const file = files[0];
    if (!file.name.toLowerCase().endsWith(".dxf")) throw Error("Choose the saved DXF for this exercise.");
    if (file.size > 512 * 1024) throw Error("Use the small sample output. Files above 512 KiB are outside this exercise.");
    const content = await file.text();
    if (run !== generation) return;
    const message = compare(sample, readDrawing(content));
    result.className = "";
    result.replaceChildren(element("strong", "Matches the reference"), message);
  } catch (error) {
    if (run !== generation) return;
    result.className = "issue";
    result.replaceChildren(element("strong", "Check this drawing"), error.message);
  }
}

// On a local file origin browsers may open an adjacent file instead of saving it.
for (const id of ["get", "getRequest", "expected"]) {
  el(id).addEventListener("click", event => {
    if (location.protocol !== "file:") return;
    const path = event.currentTarget.getAttribute("href");
    if (!Object.hasOwn(exampleFiles, path)) return;
    event.preventDefault();
    const bytes = Uint8Array.from(atob(exampleFiles[path]), c => c.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], {type:"application/octet-stream"}));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = path.split("/").at(-1);
    document.body.append(anchor);
    anchor.click();
    anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  });
}

lessons.forEach((sample, index) => {
  const b = element("button", "");
  b.type = "button";
  b.append(element("span", "0" + (index + 1)), sample.title);
  b.addEventListener("click", () => show(index));
  el("cases").append(b);
});
for (const b of document.querySelectorAll(".mode")) {
  b.addEventListener("click", () => { mode = b.dataset.mode; instructions(); });
}
el("copy").addEventListener("click", async () => {
  const node = el("prompt"), text = node.textContent;
  try {
    await navigator.clipboard.writeText(text);
    if (node.textContent === text) el("copyState").textContent = "Copied";
  } catch {
    if (node.textContent !== text) return;
    const range = document.createRange();
    range.selectNodeContents(node);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    el("copyState").textContent = "Selected. Use Copy.";
  }
});
el("upload").addEventListener("change", e => {
  checkFile(Array.from(e.target.files));
  e.target.value = "";
});
for (const event of ["dragover", "drop"]) window.addEventListener(event, e => e.preventDefault());
for (const event of ["dragover", "dragleave", "drop"]) el("drop").addEventListener(event, e => {
  e.preventDefault();
  el("drop").classList.toggle("over", event === "dragover");
  if (event === "drop") checkFile(Array.from(e.dataTransfer.files));
});
show(0);
