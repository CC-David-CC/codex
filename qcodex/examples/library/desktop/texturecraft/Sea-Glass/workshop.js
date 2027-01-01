"use strict";

const byId = id => document.getElementById(id);
const slider = byId("slider");
function position() {
  byId("preview").style.setProperty("--position", slider.value + "%");
  slider.setAttribute("aria-valuetext", slider.value + "% polished, " + (100 - slider.value) + "% frosted");
}
slider.addEventListener("input", position);
position();

let noticeTimer;
const show = text => {
  clearTimeout(noticeTimer);
  const notice = byId("notice");
  notice.textContent = text;
  notice.hidden = false;
  noticeTimer = setTimeout(() => { notice.hidden = true; }, 3500);
};
for (const button of document.querySelectorAll("[data-copy]")) {
  button.addEventListener("click", async () => {
    const source = byId(button.dataset.copy);
    try {
      await navigator.clipboard.writeText(source.textContent);
      show("Copied");
    } catch {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(source);
      selection.removeAllRanges();
      selection.addRange(range);
      show("Text selected. Use Copy on your device.");
    }
  });
}

const drop = byId("drop"), input = byId("files"), report = byId("report");
let latest = 0;
function line(kind, label, body) {
  const row = document.createElement("p");
  row.className = kind;
  const title = document.createElement("b");
  title.textContent = label;
  row.append(title, document.createTextNode(body));
  return row;
}
async function checkFiles(files) {
  const current = ++latest;
  const items = Array.from(files);
  if (items.length < 1 || items.length > 3) {
    report.replaceChildren(line("error", "Choose up to three files", "Use the .tcraft projects from this exercise."));
    return;
  }
  report.replaceChildren(line("", "Checking saved projects…", "Reading each file locally."));
  const results = [], matches = new Set();
  for (const file of items) {
    if (current !== latest) return;
    try {
      const result = await SeaGlass.verify(file);
      matches.add(result.name);
      results.push(line("done", file.name + " · " + result.name, result.detail));
    } catch (error) {
      const fallback = "Could not read this project. Try reopening it in TextureCraft and saving again.";
      results.push(line("error", file.name + " · Check this file", error.constructor === Error ? error.message : fallback));
    }
  }
  if (current !== latest) return;
  if (matches.has("Polished") && matches.has("Frosted")) {
    results.unshift(line("done", "Both finishes verified", "The teal and source match. Wear changed from 0.22 to 0.80."));
  } else if (items.length > 1 && matches.size === 1 && results.every(row => row.className === "done")) {
    results.unshift(line("error", "Same finish selected twice", "Choose both a polished and a frosted project to compare them."));
  }
  report.replaceChildren(...results);
}
byId("browse").addEventListener("click", () => input.click());
input.addEventListener("change", () => {
  if (input.files.length) checkFiles(input.files);
  input.value = "";
});
for (const type of ["dragover", "drop"]) document.addEventListener(type, event => event.preventDefault());
drop.addEventListener("dragover", () => drop.classList.add("over"));
drop.addEventListener("dragleave", () => drop.classList.remove("over"));
drop.addEventListener("drop", event => {
  drop.classList.remove("over");
  checkFiles(event.dataTransfer.files);
});
