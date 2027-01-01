// A narrow, read-only check for TextureCraft 0.7.4 Sea Glass projects.
"use strict";

const SeaGlass = (() => {
  const inputHash = "a5d61a56bd8d12b726b6c0a513625f1863e2c585c1ebe100d897d51b0234f485";
  const invalid = "This is not a complete Sea Glass archive. Save it from TextureCraft and try again.";
  const decode = bytes => new TextDecoder("utf-8", {fatal: true}).decode(bytes);
  const view = bytes => new DataView(bytes.buffer, bytes.byteOffset, bytes.length);

  function check(ok, hint = invalid) {
    if (!ok) throw new Error(hint);
  }

  async function inflate(bytes, format, expected) {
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
      check(at === expected);
      return result;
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
    return async function read(name) {
      const pos = files.get(name);
      check(pos !== undefined, "A linked file is missing. Reimport the supplied graph and save the project.");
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

  async function flatMap(png, expected, label) {
    const data = view(png), rgba = expected.length === 4;
    check(data.getUint32(0) === 0x89504e47 && data.getUint32(4) === 0x0d0a1a0a);
    const body = [], bpp = expected.length;
    let at = 8, end = false;
    while (at < png.length) {
      const n = data.getUint32(at);
      check(at + n + 12 <= png.length && body.length < 512);
      const tag = decode(png.subarray(at + 4, at + 8));
      check(crc(png.subarray(at + 4, at + n + 8)) === data.getUint32(at + n + 8));
      if (at === 8) {
        check(tag === "IHDR" && n === 13 && data.getUint32(16) === 256 && data.getUint32(20) === 256,
              "Keep both maps at 256 × 256 pixels.");
        check(png[24] === (rgba ? 8 : 16) && png[25] === (rgba ? 6 : 0) && !png[26] && !png[27] && !png[28],
              "This exercise expects the original 8-bit color and 16-bit roughness maps.");
      } else if (tag === "IDAT") {
        body.push(png.subarray(at + 8, at + 8 + n));
      } else if (tag === "IEND") {
        check(n === 0 && at + 12 === png.length);
        end = true;
      }
      at += n + 12;
    }
    check(end && body.length);
    const stride = 256 * bpp;
    const bytes = await inflate(new Uint8Array(await new Blob(body).arrayBuffer()), "deflate", 256 * (1 + stride));
    const above = new Uint8Array(stride);
    let pos = 0;
    for (let y = 0; y < 256; y++) {
      const filter = bytes[pos++];
      const line = bytes.subarray(pos, pos + stride);
      for (let x = 0; x < stride; x++) {
        line[x] += predict(filter, x >= bpp ? line[x - bpp] : 0, above[x], x >= bpp ? above[x - bpp] : 0);
        check(line[x] === expected[x % bpp], "The saved " + label + " map differs from the expected finish. Recalculate the linked fill and save again.");
      }
      above.set(line);
      pos += stride;
    }
  }

  async function layer(read, row, amber) {
    const fill = row?.kind?.Fill, link = fill?.link;
    check(row?.visible && link && link.size === 256 && link.graph === "SeaGlass",
          "Choose the visible, linked SeaGlass fill at 256 pixels.");
    check(typeof link.package === "string" && link.package.endsWith(amber ? ".mcmat" : ".mcraft"),
          "Keep the original teal source below the published amber material.");
    const source = await read("resources/" + link.package);
    if (amber) {
      const packageFile = archive(source);
      check(JSON.parse(decode(await packageFile("material.json"))).version === 3);
      check((await packageFile("source.sbs")).length > 0);
    } else {
      const bytes = new Uint8Array(await crypto.subtle.digest("SHA-256", source));
      const hash = Array.from(bytes, b => b.toString(16).padStart(2, "0")).join("");
      check(hash === inputHash, "The embedded source changed. Start with the included SeaGlass.mcraft and adjust wear on the fill layer.");
    }
    const wear = link.params?.find(p => p.id === "wear")?.value?.v;
    const close = (a, b) => Number.isFinite(a) && Math.abs(a - b) < 0.00001;
    const value = close(wear?.[0], 0.22) ? 0.22 : 0.8;
    check(Array.isArray(wear) && wear.length === 4 && wear.slice(0, 3).every(x => close(x, value))
          && close(wear[3], 1) && (!amber || value === 0.22),
          "Use 0.22 for polished or 0.80 for frosted. Amber keeps the polished finish.");
    for (const [channel, map] of [["BaseColor", "baseColor"], ["Roughness", "roughness"]]) {
      const name = link.outputs?.[map];
      check(typeof name === "string" && fill.sources?.[channel]?.Image?.name === name
            && row.channels?.[channel]?.opacity === 1 && row.channels[channel].mode === "Normal",
            "Keep the linked color and roughness channels active at full opacity.");
      const sample = Math.round(65535 * value);
      const expected = channel === "BaseColor" ? (amber ? [221, 122, 57, 255] : [20, 127, 132, 255]) : [sample >> 8, sample & 255];
      await flatMap(await read("resources/" + name), expected, channel === "BaseColor" ? "color" : "roughness");
    }
    return value;
  }

  async function verify(file) {
    check(/\.tcraft$/i.test(file.name), "Choose a .tcraft project saved from TextureCraft.");
    check(file.size <= 16 * 1024 * 1024, "This checker accepts small Sea Glass examples up to 16 MB.");
    const read = archive(new Uint8Array(await file.arrayBuffer()));
    const doc = JSON.parse(decode(await read("project.json")));
    const texture = doc.texture_sets?.[0];
    check(doc.mesh === "builtin:sphere" && doc.texture_sets?.length === 1 && texture.resolution === 256 && texture.visible,
          "Use a sphere with a single visible 256-pixel texture set.");
    check(Array.isArray(texture.stack) && [2, 3].includes(texture.stack.length)
          && new Set(texture.stack).size === texture.stack.length && texture.stack.every(Number.isSafeInteger),
          "Keep the starting paint layer and add the linked fill above it.");
    const [paint, first, second] = texture.stack.map(id => doc.layers?.[id]);
    check(paint?.kind === "Paint" && first && (texture.stack.length === 2 || second));
    const finish = await layer(read, first, false);
    if (second) {
      check(finish === 0.8, "Start the second color from the frosted project.");
      await layer(read, second, true);
      return {name: "Amber", detail: "Polished amber above frosted teal. Both layer settings, sources and all four maps checked."};
    }
    return {
      name: finish === 0.22 ? "Polished" : "Frosted",
      detail: "Teal · Wear " + finish.toFixed(2) + " · Original graph and both 256 × 256 maps checked.",
    };
  }
  return {verify};
})();
