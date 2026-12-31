"use strict";
const choices = {
  page: [0, 0, 360, "Both views come from saved DXFs. The overall size is close. Zoom in on a corner to see why the trace still needs review."],
  corner: [40, 72, 14, "The upper left corner should be square. The trace adds vertices along the bend. Check the outline before using it for precise work."],
  hole: [46, 96, 32, "At paper size each hole is 6 mm across, even though its label reads DIA 12. Import this 1:2 sheet at scale 2 for 12 mm holes. Type MEASUREGEOM, choose Radius and pick a curved edge to check its diameter."],
  text: [198, 73, 85, "The vector note is one text object. The OCR result splits the same note into three fragments. Check the spacing as well as the words."]
};
const find = id => document.getElementById(id);
function choose(button) {
  for (const item of button.parentNode.querySelectorAll("button")) {
    item.setAttribute("aria-pressed", String(item === button));
  }
}
for (const button of document.querySelectorAll("[data-area]")) {
  button.addEventListener("click", () => {
    choose(button);
    const [x, y, width, message] = choices[button.dataset.area];
    for (const image of document.querySelectorAll(".frame img")) {
      image.style.width = (36000 / width) + "%";
      image.style.left = (-100 * x / width) + "%";
      image.style.top = (-100 * y / width * 360 / 228) + "%";
    }
    find("detail").textContent = message;
  });
}
const prompts = {first: find("prompt").textContent, scan: find("second").textContent};
for (const button of document.querySelectorAll("[data-prompt]")) {
  button.addEventListener("click", () => {
    choose(button);
    find("prompt").textContent = prompts[button.dataset.prompt];
    find("feedback").textContent = "";
    find("plain").href = button.dataset.prompt === "first" ? "Try%20this.txt" : "Try%20the%20scan.txt";
  });
}
find("copy").addEventListener("click", async () => {
  const prompt = find("prompt");
  const text = prompt.textContent;
  try {
    await navigator.clipboard.writeText(text);
    if (text === prompt.textContent) find("feedback").textContent = "Copied. Paste into a desktop CADCraft QCodex session.";
  } catch {
    if (text !== prompt.textContent) return;
    const selection = window.getSelection();
    const range = document.createRange();
    prompt.focus();
    range.selectNodeContents(prompt);
    selection.removeAllRanges();
    selection.addRange(range);
    find("feedback").textContent = "Prompt selected. Use your device’s Copy command.";
  }
});
