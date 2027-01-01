"use strict";

// No network, persistent file access, automatic saves or inference.
(() => {
  const byId = id => document.getElementById(id);
  const write = (id, text) => { byId(id).textContent = text; };
  const exercises = craftExercises;
  const link = (id, mode) => "#" + id + "/" + mode;
  const modes = ["first", "change"];
  let selected, mode, active, generation = 0;

  for (const item of exercises) {
    byId("picker").add(new Option(item.name + " · " + item.title, item.id));
  }

  function list() {
    const query = byId("find").value.trim().toLowerCase();
    const nav = byId("apps");
    nav.replaceChildren();
    exercises.forEach((item, index) => {
      const strings = [item.name, item.title, item.first.prompt, item.change.prompt, item.difference];
      if (!strings.join(" ").toLowerCase().includes(query)) return;
      const entry = document.createElement("a");
      entry.href = link(item.id, mode);
      const number = document.createElement("span");
      number.textContent = String(index + 1).padStart(2, "0");
      number.setAttribute("aria-hidden", "true");
      entry.append(number, item.name);
      if (item === selected) entry.setAttribute("aria-current", "page");
      nav.append(entry);
    });
    byId("empty").hidden = nav.childElementCount > 0;
  }

  function links(id, data) {
    const target = byId(id);
    for (const el of target.querySelectorAll("a")) {
      if (el.protocol === "blob:") URL.revokeObjectURL(el.href);
    }
    target.replaceChildren();
    for (const file of data) {
      const a = document.createElement("a");
      a.href = file.path;
      a.download = file.name;
      a.textContent = file.name;
      a.title = "Download " + file.name + " · " + file.bytes.toLocaleString() + " bytes";
      // A local browser may display a project as plain text or replace the page
      // with a PDF. Serve previewable formats from memory and archives directly.
      a.dataset.path = file.path;
      if (location.protocol === "file:" && typeof practiceCopies !== "undefined" && practiceCopies[file.path]) {
        a.removeAttribute("href");
        PracticeCheck.download(file, practiceCopies[file.path]).then(blob => {
          if (a.isConnected) a.href = URL.createObjectURL(blob);
        }).catch(() => {
          // Older browsers can open the original file alongside the exercise.
          a.target = "_blank";
          a.rel = "noopener";
          a.href = file.path;
        });
      }
      target.append(a);
    }
  }

  function adjacent(step) {
    const total = exercises.length * 2;
    const index = (exercises.indexOf(selected) * 2 + modes.indexOf(mode) + step + total) % total;
    const other = exercises[Math.floor(index / 2)];
    const nav = byId(step < 0 ? "previous" : "next");
    nav.href = link(other.id, modes[index % 2]);
    const label = other.name + (index % 2 ? " · Change it" : " · First try");
    nav.textContent = step < 0 ? "← " + label : label + " →";
  }

  function show() {
    const [id, variant] = location.hash.slice(1).split("/");
    selected = exercises.find(item => item.id === id) || exercises[0];
    mode = modes.includes(variant) ? variant : modes[0];
    const item = selected;
    active = item[mode];
    generation++;
    document.title = item.name + " · " + item.title + " · Craft practice";
    byId("picker").value = item.id;
    list();
    for (const key of modes) byId(key).setAttribute("aria-pressed", String(key === mode));
    write("app", item.name);
    write("command", "qcodex --app " + item.id.slice(0, -5));
    write("version", "Tested with " + item.version);
    write("title", item.title);
    write("difference", mode === "change" ? item.difference : "");
    write("setup", item.inputs.length ?
      "Start with this file in an empty project folder." :
      "Start with a blank " + item.name + " session in a new project folder.");
    links("inputs", item.inputs);
    write("request", active.prompt);
    write("copied", "");
    write("tip", item.tip);
    write("checked", active.checked + ".");
    write("inspect", item.inspect);
    write("feedback", "");
    write("scope", PracticeCheck.scope[item.id]);
    const run = active.run;
    write("tested", "Tested on Ubuntu with " + item.name + " " + item.version + " at " +
      item.commit.slice(0, 12) + ". The example used " + run.linkedCalls +
      " linked tool calls and " + run.freshCalls + " more in a new process." +
      (run.closedInTime ? "" : " The first window outlasted the short timeout. A repeat closed in " +
        run.repeatCloseSeconds + " seconds on a software renderer."));
    byId("help").open = byId("limits").open = byId("launch").open = false;
    byId("choose").disabled = false;
    byId("files").value = "";
    write("needed", active.files.map(f => f.name).join(" + "));
    byId("choose").textContent = "Choose saved " + (active.files.length === 1 ? "file" : "files");
    links("downloads", active.files);
    adjacent(-1);
    adjacent(1);
  }

  async function copy() {
    const token = generation;
    try {
      await navigator.clipboard.writeText(active.prompt);
      if (token === generation) write("copied", "Copied. Paste into your desktop session.");
    } catch {
      if (token !== generation) return;
      const range = document.createRange();
      range.selectNodeContents(byId("request"));
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      write("copied", "Request selected. Use Copy or press Ctrl+C (⌘C on Mac).");
    }
  }

  function feedback(state, message) {
    byId("feedback").dataset.state = state;
    write("feedback", message);
  }

  async function check() {
    const files = Array.from(byId("files").files);
    if (!files.length) return;
    const token = generation;
    byId("choose").disabled = true;
    feedback("pending", "Reading the selected files…");
    try {
      const result = await PracticeCheck.compare(selected, mode, files);
      if (token === generation) feedback(result.state, result.message);
    } catch {
      if (token === generation) feedback("error", "The checker could not read this format. Try reopening the saved project in the editor.");
    } finally {
      if (token === generation) {
        byId("files").value = "";
        byId("choose").disabled = false;
      }
    }
  }

  byId("find").addEventListener("input", list);
  byId("picker").addEventListener("change", event => { location.hash = link(event.target.value, mode); });
  for (const key of modes) byId(key).addEventListener("click", () => { location.hash = link(selected.id, key); });
  byId("copy").addEventListener("click", copy);
  byId("choose").addEventListener("click", () => byId("files").click());
  byId("files").addEventListener("change", check);
  window.addEventListener("hashchange", () => {
    const keepTab = modes.includes(document.activeElement.id);
    show();
    if (!keepTab) {
      byId("exercise").focus({preventScroll: true});
      window.scrollTo(0, 0);
    }
  });
  show();
})();
