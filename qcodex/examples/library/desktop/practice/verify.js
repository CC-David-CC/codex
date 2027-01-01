// Local, read-only checks for the small desktop exercises in this folder.
"use strict";

const PracticeCheck = (() => {
  const scope = {
    wordcraft: "Checks both saved paragraphs and their Word styles.",
    gridcraft: "Checks the eight cells, the SUM formula and its saved result. Change a cost to verify live recalculation.",
    deckcraft: "Checks the two slides and each named text box in the sample layout. Other layouts need manual review.",
    pdfcraft: "Compares the page content from this two-page input. Other PDF writers may encode the same page differently.",
    photocraft: "Checks layer metadata, saved tile references and every pixel of the PNG. Open the project to confirm both layers render.",
    vectorcraft: "Checks the original rectangle, ellipse bounds and teal fill in the project and exported SVG.",
    designcraft: "Checks page size, editable story, alignment and the requested type styles. Review the rendered layout for fit.",
    figcraft: "Checks the frame, greeting and parent relationship.",
    cadcraft: "Checks the metric units, closed polyline and circle in a CADCraft DXF.",
    anicraft: "Checks stage timing, an amber curved shape or graphic symbol, and horizontal motion keys. View the last frame to check the shape.",
    filmcraft: "Checks the sequence, frame rate, text, size and baseline. Inspect the preview in FilmCraft.",
    soundcraft: "Checks session and track names, order, track type and absence of recorded clips.",
    lightcraft: "Checks the export dimensions and decoded pixels against the reference for this build.",
    effectcraft: "Checks composition settings, a single white text layer and both position keys.",
    texturecraft: "Checks the sphere, texture size and recorded teal stroke across the center in the default view. Render to confirm the paint is visible.",
    materialcraft: "Checks the Tide graph size, teal node, port and wire in the saved package.",
    solidcraft: "Checks the four sketch edges and extrusion settings in both files. The editor must measure the solid and confirm undo and redo."
  };

  class Mismatch extends Error {}
  const invalid = "This file differs from the example format. Try reopening it in the editor.";
  const decode = bytes => new TextDecoder("utf-8", {fatal: true}).decode(bytes);
  const view = bytes => new DataView(bytes.buffer, bytes.byteOffset, bytes.length);
  const json = bytes => JSON.parse(decode(bytes));
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  const close = (a, b) => Number.isFinite(a) && Math.abs(a - b) < 0.00001;
  const teal = rgb => Array.isArray(rgb) && [0, 0.21586053, 0.21586053].every((v, i) => close(rgb[i], v));

  function check(ok, hint = invalid) {
    if (!ok) throw new Mismatch(hint);
  }

  function one(values, hint) {
    check(values.length === 1, hint);
    return values[0];
  }

  function xml(bytes) {
    const text = decode(bytes);
    check(!/<!DOCTYPE|<!ENTITY|<\?xml-stylesheet/i.test(text));
    const doc = new DOMParser().parseFromString(text, "application/xml");
    check(!doc.querySelector("parsererror"));
    return doc;
  }
  const tags = (el, name) => Array.from(el.getElementsByTagNameNS("*", name));
  const values = el => tags(el, "t").map(n => n.textContent).join("");

  // The same bounded ZIP reader used in the Sea Glass texture workshop.
  async function inflate(bytes, format, expected, exact = true) {
    check(typeof DecompressionStream === "function", "Open this workshop in a browser with local decompression support.");
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream(format));
    const reader = stream.getReader();
    const result = new Uint8Array(expected);
    let at = 0;
    try {
      while (true) {
        const {done, value} = await reader.read();
        if (done) break;
        check(at + value.length <= expected);
        result.set(value, at);
        at += value.length;
      }
      if (exact) check(at === expected);
      return result.subarray(0, at);
    } finally {
      await reader.cancel().catch(() => {});
    }
  }

  function crc(bytes) {
    let value = -1;
    for (const byte of bytes) {
      value ^= byte;
      for (let bit = 0; bit < 8; bit++) value = (value >>> 1) ^ (value & 1 ? 0xedb88320 : 0);
    }
    return ~value >>> 0;
  }

  // Read selected entries in memory. TextureCraft can use ZIP64 sizes even for small maps.
  function archive(bytes) {
    check(bytes.length >= 22);
    const data = view(bytes);
    const end = bytes.length - 22;
    const u16 = offset => data.getUint16(offset, true);
    const u32 = offset => data.getUint32(offset, true);
    check(u32(end) === 0x06054b50 && !u16(end + 20) && !u32(end + 4));
    const count = u16(end + 10);
    let at = u32(end + 16);
    const directory = at;
    check(at + u32(end + 12) === end && count > 0 && count <= 200 && count === u16(end + 8));
    const files = new Map();
    for (let i = 0; i < count; i++) {
      check(at + 46 <= end && u32(at) === 0x02014b50 && !(u16(at + 8) & 1));
      const length = u16(at + 28);
      check(length > 0 && length < 512);
      const name = decode(bytes.subarray(at + 46, at + 46 + length));
      check(!files.has(name));
      files.set(name, at);
      at += 46 + length + u16(at + 30) + u16(at + 32);
    }
    check(at === end);
    const read = async name => {
      const pos = files.get(name);
      check(pos !== undefined, "A required part of the project is missing. Open the saved project to inspect it.");
      const method = u16(pos + 10);
      let header = u32(pos + 42), packed = u32(pos + 20), length = u32(pos + 24);
      const marker = 0xffffffff;
      if ([length, packed, header].includes(marker)) {
        let extra = pos + 46 + u16(pos + 28);
        const limit = extra + u16(pos + 30);
        while (extra + 4 <= limit) {
          const tag = u16(extra), stop = extra + 4 + u16(extra + 2);
          check(stop <= limit);
          if (tag === 1) {
            let cursor = extra + 4;
            const small = () => {
              check(cursor + 8 <= stop && u32(cursor + 4) === 0);
              const n = u32(cursor);
              cursor += 8;
              return n;
            };
            if (length === marker) length = small();
            if (packed === marker) packed = small();
            if (header === marker) header = small();
            break;
          }
          extra = stop;
        }
      }
      check(length <= 2 * 1024 * 1024 && header + 30 <= directory && u32(header) === 0x04034b50);
      check(u16(header + 8) === method && (method === 0 || method === 8));
      const next = header + 30 + u16(header + 26);
      const start = next + u16(header + 28);
      check(start + packed <= directory && decode(bytes.subarray(header + 30, next)) === name);
      const body = bytes.subarray(start, start + packed);
      const out = method === 0 ? body : await inflate(body, "deflate-raw", length);
      check(out.length === length && crc(out) === u32(pos + 16));
      return out;
    };
    read.names = [...files.keys()];
    return read;
  }

  function predict(filter, a, b, c) {
    switch (filter) {
      case 0: return 0;
      case 1: return a;
      case 2: return b;
      case 3: return (a + b) >> 1;
      case 4: {
        const p = a + b - c;
        const da = Math.abs(p - a), db = Math.abs(p - b), dc = Math.abs(p - c);
        return da <= db && da <= dc ? a : db <= dc ? b : c;
      }
      default: throw new Error(invalid);
    }
  }

  async function digest(bytes) {
    check(globalThis.crypto?.subtle, "This browser cannot compare file contents offline. Open the reference alongside your work.");
    const value = await crypto.subtle.digest("SHA-256", bytes);
    return Array.from(new Uint8Array(value), x => x.toString(16).padStart(2, "0")).join("");
  }

  async function png(bytes, width, height, expected) {
    const d = view(bytes);
    check(d.getUint32(0) === 0x89504e47 && d.getUint32(4) === 0x0d0a1a0a && d.getUint32(8) === 13);
    check(d.getUint32(16) === width && d.getUint32(20) === height,
      "Check the export size. Expected " + width + " × " + height + " pixels.");
    check(bytes[24] === 8 && [2, 6].includes(bytes[25]) && !bytes[26] && !bytes[27] && !bytes[28],
      "Use a standard 8-bit RGB or RGBA PNG for this exercise.");
    const channels = bytes[25] === 6 ? 4 : 3;
    const parts = [];
    let end = false;
    for (let at = 8, i = 0; at < bytes.length && i < 512; i++) {
      const n = d.getUint32(at);
      const stop = at + 8 + n;
      check(stop + 4 <= bytes.length && crc(bytes.subarray(at + 4, stop)) === d.getUint32(stop));
      const kind = decode(bytes.subarray(at + 4, at + 8));
      if (!i) check(kind === "IHDR");
      if (kind === "IDAT") parts.push(bytes.subarray(at + 8, stop));
      if (kind === "IEND") {
        end = n === 0 && stop + 4 === bytes.length;
        break;
      }
      at = stop + 4;
    }
    check(end && parts.length);
    const stride = width * channels + 1;
    const raw = await inflate(new Uint8Array(await new Blob(parts).arrayBuffer()), "deflate", stride * height);
    const result = new Uint8Array(width * height * 3);
    let j = 0;
    for (let row = 0; row < raw.length; row += stride) {
      for (let i = 0; i < stride - 1; i++) {
        const k = row + 1 + i;
        const left = i >= channels ? raw[k - channels] : 0;
        const above = row ? raw[k - stride] : 0;
        const corner = row && i >= channels ? raw[k - stride - channels] : 0;
        raw[k] += predict(raw[row], left, above, corner);
        if (i % channels === 3) check(raw[k] === 255, "The preview should be opaque.");
        else result[j++] = raw[k];
      }
    }
    check(await digest(result) === expected, "The decoded pixels differ. Check the input, edit direction or exposure, and export settings.");
  }

  async function pdfcraft([bytes], changed) {
    // PDFCraft 0.24 writes this exercise as an uncompressed drawing and a small object stream.
    check(bytes.length < 65536);
    const text = new TextDecoder("latin1").decode(bytes);
    check(text.startsWith("%PDF-") && text.trim().endsWith("%%EOF"));
    const streams = [...text.matchAll(/\nstream\r?\n/g)];
    check(streams.length === 3, "Extract one page from the supplied input.pdf with PDFCraft.");
    const payload = i => {
      const start = streams[i].index + streams[i][0].length;
      const end = text.indexOf("\nendstream", start);
      check(end > start);
      return bytes.subarray(start, end);
    };
    const objects = decode(await inflate(payload(1), "deflate", 65536, false));
    check((objects.match(/\/Type\s*\/Page\b/g) || []).length === 1 && /\/Count\s+1\b/.test(objects),
      "The saved copy should contain exactly one page.");
    const ref = /\/Contents\s+(\d+)\s+0\s+R/.exec(objects);
    check(ref && text.slice(0, streams[0].index).includes("\n" + ref[1] + " 0 obj\n"));
    const drawing = new TextEncoder().encode(decode(payload(0)).trim());
    const expected = changed ? "419d35928121cbd43bab08192857aaafca120dd2133e7362b8a8d3241e3c15e3" :
      "8cdac1c81a26dd19d07125ae301efa73b0663034c4ca4e39b2230353c9d0d62d";
    check(await digest(drawing) === expected, "The page content differs. Check the requested page number and heading.");
  }

  async function photocraft([project, preview], changed) {
    const read = archive(project);
    const doc = json(await read("manifest.json")).document;
    const [a, b] = doc.layers;
    check(doc.size.width === 240 && doc.size.height === 160 && doc.layers.length === 2 &&
      a.id !== b.id && a.visible && b.visible && same(a.content, b.content), "Keep two separate, visible copies of the same layer.");
    const tile = one(a.content.surface.tiles);
    const expected = changed ? "7eeff8e03a8fc281e50f100c39b55d8da9a1b75ca0742ab17cb4bbc309cfff75" :
      "60ad232417e04c7fece20df167f34bf74b1ac2af8ada95257615c67251f56c52";
    check(tile.hash === expected, "Check the direction of the canvas flip in the editable file.");
    await read("tiles/" + tile.hash + ".zst");
    await png(preview, 240, 160, changed ? "b851c27b29382df07e08e40af64b7418f0c1734526d6099bb56083f44434f8ff" :
      "2325a12fc45cef39bf625f56e4fc02c01efb434051fdb83f83f03061b89734cb");
  }

  async function lightcraft([bytes], changed) {
    await png(bytes, changed ? 150 : 120, changed ? 100 : 80, changed ?
      "095889784e14861042942dae327022c45b4b12c64cb6c9a33a95ad8722612ac1" :
      "f30b69c27f0be64a3cfba7bb1aa39df595bc5cb7364fd3d10924bb6974d37fb1");
  }

  async function wordcraft([bytes], changed) {
    const doc = xml(await archive(bytes)("word/document.xml"));
    const paragraphs = tags(doc, "p");
    const expected = changed ? ["Trail journal", "Pack a map."] : ["Field notes", "Bring water."];
    check(same(paragraphs.map(values), expected), "Check both paragraphs, including the period on the second line.");
    const style = p => tags(p, "pStyle")[0]?.getAttributeNS(
      "http://schemas.openxmlformats.org/wordprocessingml/2006/main", "val") || "Normal";
    check(same(paragraphs.map(style), ["Title", "Normal"]), "Use the Title paragraph style followed by Normal.");
  }

  async function gridcraft([bytes], changed) {
    const read = archive(bytes);
    const sheet = xml(await read("xl/worksheets/sheet1.xml"));
    const strings = tags(xml(await read("xl/sharedStrings.xml")), "si").map(values);
    const cells = new Map(tags(sheet, "c").map(c => [c.getAttribute("r"), c]));
    const expected = {A1: "Item", B1: "Cost", A2: "Food", B2: 40, A3: "Travel", B3: changed ? 35 : 20,
      A4: "Total", B4: changed ? 75 : 60};
    for (const [address, want] of Object.entries(expected)) {
      const cell = cells.get(address);
      const hint = "Check " + address + ". Its saved value should be " + want + ".";
      check(cell, hint);
      const value = one(tags(cell, "v"), hint).textContent;
      check((cell.getAttribute("t") === "s" ? strings[Number(value)] : Number(value)) === want, hint);
    }
    const hint = "B4 must still contain the formula =SUM(B2:B3).";
    check(one(tags(cells.get("B4"), "f"), hint).textContent === "SUM(B2:B3)", hint);
  }

  async function deckcraft([bytes], changed) {
    const read = archive(bytes);
    const slides = read.names.filter(n => /^ppt\/slides\/slide\d+\.xml$/.test(n)).sort();
    check(same(slides, ["ppt/slides/slide1.xml", "ppt/slides/slide2.xml"]),
      "Keep exactly two slides. Inspect the existing slides before creating another one.");
    const expected = [{8: "Gardens"}, {
      2: "Planning", 4: "01", 5: changed ? "Collect seeds" : "Check sunlight",
      6: "02", 7: changed ? "Label trays" : "Plan irrigation", 8: "Gardens", 9: "02  /  02"
    }];
    for (const [index, name] of slides.entries()) {
      const doc = xml(await read(name));
      const want = new Map(Object.entries(expected[index]).map(([n, text]) => ["TextBox " + n, text]));
      for (const shape of tags(doc, "sp")) {
        const text = values(shape);
        if (!text) continue;
        const key = one(tags(shape, "cNvPr")).getAttribute("name");
        const hint = ["TextBox 4", "TextBox 6"].includes(key) ?
          "Keep 01 and 02 in their own boxes. Put the new text beside each number." :
          "Check the heading, task boxes and footer on slide " + (index + 1) + " in the sample layout.";
        check(want.get(key) === text, hint);
        want.delete(key);
      }
      check(want.size === 0, "A text box from the sample layout is missing on slide " + (index + 1) + ".");
    }
  }

  async function designcraft([bytes], changed) {
    const doc = json(await archive(bytes)("document.json"));
    const spread = one(doc.spreads, "Use a single spread.");
    const page = one(spread.pages, "Use a single A4 page.");
    check(close(page.width * 25.4 / 72, 210) && close(page.height * 25.4 / 72, 297), "Use portrait A4.");
    const story = one(Object.values(doc.stories), "Keep both lines in the same editable story.");
    const title = changed ? "Winter Walk" : "Spring Fair";
    const frame = one(story.frames);
    check(spread.items.some(item => item.id === frame) && story.text === title + "\nSaturday in the park",
      "Check the text and line break inside the frame.");
    const [heading, body] = story.chars;
    check(story.chars.length === 2 && heading.over.fontStyle === "Bold" && heading.over.size === 60 &&
      [title.length, title.length + 1].includes(heading.len) && body.over.size === 26 &&
      story.paras.length > 0 && story.paras.every(p => p.para.align === "center"),
      "Center both lines. Set the heading to 60 pt bold and the second line to 26 pt.");
  }

  async function figcraft([bytes], changed) {
    const doc = json(await archive(bytes)("document.json"));
    const nodes = Object.values(doc.nodes);
    const frame = one(nodes.filter(n => n.type === "frame"), "Use one frame for this card.");
    const heading = one(nodes.filter(n => n.type === "text"), "Add a single editable greeting.");
    check(frame.name === "Welcome card" && frame.width === 320 && frame.height === 180,
      "Check the frame name and size.");
    check(heading.parent === frame.id && frame.children.includes(heading.id), "Move the heading into the frame.");
    check(heading.characters === (changed ? "Good morning" : "Welcome home"), "Check the requested greeting.");
  }

  async function vectorcraft([file, svg], changed) {
    const [x, y] = changed ? [120, 50] : [140, 56];
    const layers = json(file).document.layers;
    const paths = layers.flatMap(layer => layer.kind.children || []).filter(c => c.kind.type === "path");
    check(paths.length === 2, "Keep the original rectangle and add a single ellipse.");
    const points = path => one(path.kind.path.subpaths).anchors.map(a => a.p);
    const has = (path, want) => {
      const found = points(path);
      return found.length === want.length && want.every(p => found.some(v => same(v, p)));
    };
    one(paths.filter(p => has(p, [[24,35],[24,105],[74,35],[74,105]])), "Check the original rectangle.");
    const target = one(paths.filter(p => has(p, [[x,y+24],[x+24,y],[x+24,y+48],[x+48,y+24]])),
      "Check the ellipse bounds. The request gives the top left of the 48 × 48 box.");
    const color = one(target.appearance.items.filter(n => n.kind === "fill")).paint.color;
    check(close(color.r, 0) && close(color.g, 128/255) && close(color.b, 128/255), "Use the teal fill #008080.");
    const doc = xml(svg);
    const rect = one(tags(doc, "rect"));
    const circle = one(tags(doc, "circle"));
    const attr = (el, keys) => keys.map(k => Number(el.getAttribute(k)));
    check(same(attr(rect, ["x","y","width","height"]), [24,35,50,70]) &&
      same(attr(circle, ["cx","cy","r"]), [x+24,y+24,24]) && circle.getAttribute("fill").toLowerCase() === "#008080",
      "The exported SVG differs. Export again after saving the project.");
  }

  async function anicraft([bytes], changed) {
    const data = json(bytes);
    const doc = data.document;
    check(doc.stage.width === 960 && doc.stage.height === 540 && doc.stage.fps === (changed ? 30 : 24),
      "Check the stage dimensions and the requested frame rate.");
    const scene = one(doc.scenes);
    const layer = one(scene.timeline.layers);
    const key = one(layer.keyframes, "This example uses one motion span.");
    check(key.start === 0 && key.duration === 96, "Use 96 frames in total, including the first frame.");
    const item = one(key.elements);
    const hint = "Check the visible amber shape and curved outline.";
    check(layer.visible && item.color?.alpha > 0, hint);
    let shape = item.kind.Shape;
    if (item.kind.Symbol) {
      // Auto-tweening can place the fill and its outline inside one graphic.
      // The outer instance still owns the motion keys.
      const ref = item.kind.Symbol;
      const symbol = one(doc.library.filter(s => s.id === ref.symbol), hint);
      check(symbol.kind === "Graphic" && ref.first_frame === 0, hint);
      const inner = one(symbol.timeline.layers, hint);
      const frame = one(inner.keyframes, hint);
      check(inner.visible && frame.start === 0 && frame.duration > 0 && !frame.motion, hint);
      const parts = frame.elements;
      check(parts.length <= 2 && parts.every(e => e.kind.Shape && e.color?.alpha > 0), hint);
      shape = one(parts.filter(e => e.kind.Shape.fill), hint).kind.Shape;
    }
    const color = shape?.fill?.Solid;
    check(color && color.r > color.g && color.g > color.b && color.g > 0.55 && color.a === 1 &&
      Number.isSafeInteger(shape.path) && (data.paths[shape.path]?.match(/C/g) || []).length >= 4, hint);
    const track = one(key.motion.tracks);
    const first = track.keys[0], last = track.keys.at(-1);
    check(key.motion.target === item.id && track.property === "x" && first.frame === 0 &&
      last.frame === 95 && Number.isFinite(first.value) && Number.isFinite(last.value) && first.value !== last.value, "Set different horizontal positions at frame indices 0 and 95.");
  }

  async function filmcraft([bytes], changed) {
    const project = json(bytes).project;
    const item = one(Object.values(project.items).filter(i => i.kind.Sequence), "Use one Opening sequence.");
    const sequence = item.kind.Sequence;
    const settings = sequence.settings;
    check(item.name === "Opening" && settings.width === 640 && settings.height === 360 &&
      settings.frame_rate.num === 24 && settings.frame_rate.den === 1, "Check the Opening sequence size and frame rate.");
    const clip = one(sequence.video_tracks.flatMap(t => t.items), "Check for extra title clips.");
    const text = one(clip.effects.filter(e => e.enabled && e.params.text), "Use one editable title.").params;
    const point = text.position.value.Vec2;
    check(text.text.value.Text === (changed ? "Quiet sky" : "First light"), "Check the title in the timeline.");
    check(text.size.value.Float === 64 && point.x === 175 && point.y === 201,
      "Set size 64 and start the first baseline at (175, 201).");
  }

  async function soundcraft([bytes], changed) {
    const d = json(bytes);
    check(d.name === "Voices" && same(d.tracks.map(t => t.name), changed ? ["Guide","Visitor"] : ["Host","Guest"]),
      "Check both track names, their order and the Voices session name.");
    check(!Object.keys(d.sources).length &&
      d.tracks.every(t => t.kind === "Audio" && t.playlists.every(p => !p.clips.length)),
      "Leave both audio tracks empty.");
  }

  async function effectcraft([bytes], changed) {
    const comp = one(Object.values(json(bytes).items).map(n => n.kind).filter(n => n.type === "Comp"),
      "Use a single composition.");
    const ticks = 254016000000;
    check(comp.width === 640 && comp.height === 360 && comp.frame_rate.num === 24 &&
      comp.frame_rate.den === 1 && comp.duration === 4 * ticks, "Check the composition size, rate and 4-second duration.");
    const layer = one(comp.layers, "Keep a single title layer and put both keyframes on it.");
    const groups = layer.props.children;
    const text = one(groups.filter(g => g.match === "text")).children[0].value.v;
    check(text.text === (changed ? "Sunrise" : "Welcome") && text.apply_fill && same(text.fill, [1,1,1,1]),
      "Check the title and its white fill.");
    const position = one(groups.flatMap(g => g.children || []).filter(p => p.match === "position"));
    const [a, b] = position.keys;
    check(position.keys.length === 2 && a.time === 0 && a.value.v[0] < 0 &&
      b.time === 1.5 * ticks && same(b.value.v.slice(0,2), [320,180]),
      "Use two position keys, from the left at time zero to the center at 1.5 seconds.");
  }

  // TextureCraft 0.7.4 saves world-space stamps in the version 3 replay.
  // In the default view, project each center onto the unit sphere's image.
  // Screen distances below are fractions of the sphere's apparent radius.
  function acrossSphere(blob, span) {
    if (!span) return false;
    const {at, count} = span;
    // Four little-endian floats (x, y, z, radius) and three orientation words.
    const stride = 22;
    check(Number.isSafeInteger(at) && at >= 0 && Number.isSafeInteger(count) &&
      count > 0 && count <= (blob.byteLength - at) / stride);
    const yaw = 0.6, pitch = 0.25, distance = 5.5705957;
    const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
    const extent = Math.sqrt(distance * distance - 1);
    let left = false, right = false, center = false;
    for (let i = 0; i < count; i++) {
      const offset = at + i * stride;
      const x = blob.getFloat32(offset, true), y = blob.getFloat32(offset + 4, true);
      const z = blob.getFloat32(offset + 8, true), radius = blob.getFloat32(offset + 12, true);
      check(Math.abs(Math.hypot(x, y, z) - 1) < 0.01 && radius > 0 && Number.isFinite(radius));
      const depth = x * sy + z * cy;
      const facing = depth * cp + y * sp;
      if (facing <= 1 / distance) continue;
      const scale = extent / (distance - facing);
      const u = (x * cy - z * sy) * scale;
      const v = (y * cp - depth * sp) * scale;
      // Use the inner half of the brush footprint. Soft outer edges can be faint.
      if (Math.hypot(u, v) <= 0.15 + radius * scale / 2) center = true;
      if (u < -0.1) left = true;
      if (u > 0.1) right = true;
    }
    return left && center && right;
  }

  async function texturecraft([bytes], changed) {
    const read = archive(bytes);
    const project = json(await read("project.json"));
    check(project.mesh === "builtin:sphere" && one(project.texture_sets).resolution === (changed ? 512 : 256),
      "Check the sphere and its texture resolution.");
    const strokes = await read("paint_strokes.json");
    check(decode(strokes.subarray(0, 4)) === "TCSR" && !view(strokes).getUint32(8, true));
    const end = 12 + view(strokes).getUint32(4, true);
    check(end <= strokes.length);
    const history = json(strokes.subarray(12, end));
    check(history.version === 3);
    const operations = history.targets.flatMap(t => t.operations);
    check(operations.length && operations.every(a => !a.erase && teal(a.values.BaseColor)),
      "Check the recorded paint stroke and teal base color.");
    const blob = view(strokes.subarray(end));
    let next = 0, across = false;
    for (const operation of operations) {
      const span = operation.placement.World?.dabs;
      check(span && span.at >= next, "Paint in the 3D view of the sphere.");
      if (acrossSphere(blob, span)) across = true;
      next = span.at + span.count * 22;
    }
    check(across, "Paint a single teal stroke through the middle, reaching both sides of the center in the default view.");
    const raster = one(read.names.filter(n => /^pixels\/layer_\d+_baseColor\.bin$/.test(n)));
    check((await read(raster)).length > 16, "Save the painted texture before checking it.");
  }

  async function materialcraft([bytes], changed) {
    const doc = xml(await archive(bytes)("package.sbs"));
    const field = (el, path) => el.querySelector(":scope > " + path)?.getAttribute("v");
    const graph = one(tags(doc, "graph"), "Create Tide in a new package so it opens as the only graph.");
    const size = one(tags(graph, "option").filter(n => field(n, "name") === "defaultParentSize"));
    check(field(graph, "identifier") === "Tide" && field(size, "value") === (changed ? "9x9" : "8x8"),
      "Check the Tide graph name and both pixel dimensions.");
    const nodes = tags(graph, "compNode");
    const filters = kind => nodes.filter(n => field(n, "compImplementation > compFilter > filter") === kind);
    const source = one(filters("uniform").filter(n => tags(n, "parameter").some(p => {
      if (field(p, "name") !== "outputcolor") return false;
      const rgba = field(p, "paramValue > constantValueFloat4").trim().split(/\s+/).map(Number);
      return rgba.length === 4 && teal(rgba) && rgba[3] === 1;
    })), "Check the teal uniform color node.");
    const levels = one(filters("levels"), "Use one Levels node.");
    const edge = one(tags(levels, "connection"), "Levels needs one incoming connection.");
    const output = one(tags(source, "compOutput"));
    const uid = field(source, "uid"), port = field(output, "uid");
    check(uid && port && field(edge, "identifier") === "input1" && field(edge, "connRef") === uid &&
      field(edge, "connRefOutput") === port, "Trace the Levels input to the teal node and its output port.");
  }

  function rectangle(points, width, height) {
    const corners = [[0,0],[width,0],[width,height],[0,height]];
    return points.length === 4 && corners.every(corner => points.some(p => same(p, corner))) &&
      points.every((p,i) => p[0] === points[(i+1)%4][0] || p[1] === points[(i+1)%4][1]);
  }

  async function cadcraft([bytes], changed) {
    const dxf = decode(bytes).replace(/\r/g, "");
    check(/\$INSUNITS\s+70\s+4\s/.test(dxf), "Set drawing units to millimeters.");
    const parts = dxf.split("\nENTITIES\n");
    check(parts.length === 2);
    const section = parts[1].split(/\n *0\nENDSEC\n/);
    check(section.length > 1);
    const lines = section[0].split("\n");
    check(lines.length % 2 === 0);
    const entities = new Map();
    let current;
    for (let i = 0; i + 1 < lines.length; i += 2) {
      const code = Number(lines[i]), value = lines[i + 1].trim();
      if (code === 0) {
        check(!entities.has(value), "Remove duplicate entities.");
        current = new Map();
        entities.set(value, current);
      } else {
        if (!current.has(code)) current.set(code, []);
        current.get(code).push(Number(value));
      }
    }
    const poly = entities.get("LWPOLYLINE"), circle = entities.get("CIRCLE");
    check(entities.size === 2 && poly && circle, "Use one closed polyline and one circle.");
    check((poly.get(70)[0] & 1) && poly.get(90)[0] === 4 && poly.get(20).length === 4 &&
      rectangle(poly.get(10).map((x,i) => [x, poly.get(20)[i]]), 80, 50),
      "Check the closed rectangle and its lower left corner at the origin.");
    check(same([10,20,40].map(k => one(circle.get(k))), [20,25,changed ? 8 : 6]),
      "Check the circle center and radius.");
  }

  async function solidcraft(files, changed) {
    const [width, length] = changed ? [90,36] : [80,50];
    for (const [i, bytes] of files.entries()) {
      const doc = json(await archive(bytes)("document.json"));
      const [base, feature] = doc.features;
      check(doc.features.length === 2 && base.type === "sketch" && base.plane.name === "XY" &&
        !base.suppressed && feature.type === "extrude" && feature.sketch === base.id && !feature.suppressed,
        "Keep the XY sketch and its editable extrusion in each timeline.");
      const {curves, points} = base.sketch;
      const hint = "Check the rectangle size and the four connected edges from the origin.";
      check(curves.length === 4 && curves.every(c => c.type === "line" && !c.construction &&
        Number.isInteger(c.a) && Number.isInteger(c.b) && c.a !== c.b), hint);
      const unused = curves.slice(1);
      const first = curves[0].a;
      const corners = [points[first].pos];
      let index = curves[0].b;
      while (unused.length) {
        corners.push(points[index].pos);
        const next = unused.findIndex(c => c.a === index || c.b === index);
        check(next >= 0, hint);
        const edge = unused.splice(next, 1)[0];
        index = edge.a === index ? edge.b : edge.a;
      }
      check(first === index && rectangle(corners, width, length), hint);
      check(feature.operation === "new_body" && Number(feature.extent.distance) === (i ? 10 : 8) &&
        feature.extent.direction === "positive" && feature.extent.convention === "total_distance",
        "Plate.sc needs 8 mm and Plate10.sc needs 10 mm. Check each original extrusion.");
    }
  }

  const validators = {wordcraft, gridcraft, deckcraft, pdfcraft, photocraft, vectorcraft, designcraft,
    figcraft, cadcraft, anicraft, filmcraft, soundcraft, lightcraft, effectcraft, texturecraft, materialcraft, solidcraft};

  async function compare(item, mode, files) {
    const expected = item[mode].files;
    try {
      check(files.length === expected.length && expected.every(e => files.some(f => f.name === e.name)),
        "Choose " + expected.map(e => e.name).join(" and ") + (expected.length > 1 ? " together." : "."));
      check(files.every(f => f.size > 0 && f.size <= 8 * 1024 * 1024),
        "Choose nonempty practice files up to 8 MiB each.");
      const ordered = expected.map(e => files.find(f => f.name === e.name));
      const data = await Promise.all(ordered.map(async file => new Uint8Array(await file.arrayBuffer())));
      const validate = validators[item.id];
      const changed = mode === "change";
      try {
        await validate(data, changed);
      } catch (failure) {
        // A model may copy a worked example even when the request has changed.
        try {
          await validate(data, !changed);
        } catch {
          throw failure;
        }
        const other = changed ? "First try" : "Change it";
        return {state: "review", message: "These files match “" + other + "”. " +
          (changed ? item.difference : "Check the values in the first request.")};
      }
      return {state: "match", message: "The checked properties match. Reopen your work in " + item.name + " to review it."};
    } catch (error) {
      if (error instanceof Mismatch) return {state: "review", message: error.message};
      return {state: "error", message: "Could not verify this format. Reopen the saved project in " + item.name + " and compare it with the reference."};
    }
  }

  async function download(file, encoded) {
    check(file.bytes > 0 && file.bytes <= 1048576);
    const packed = Uint8Array.from(atob(encoded), c => c.charCodeAt(0));
    const bytes = await inflate(packed, "deflate", file.bytes);
    check(await digest(bytes) === file.sha256);
    return new Blob([bytes], {type: "application/octet-stream"});
  }

  return {compare, scope, download};
})();
