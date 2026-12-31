"""Read-only check for a rectangular XY plate extruded from a sketch with round holes.

A closed box and a plate with the holes left open can have the same bounding
dimensions. Check the sketch, the measured volume, the two end faces and each
cylindrical wall. Preserve the native measurement for every other design.
"""

import json
import math

from solid_sections import close, number, point, require


def xy(p):
    x, y = p
    return number(x), number(y)


def circle(loop, curves):
    require(1 <= len(loop) <= 64)
    row = curves[loop[0]]
    x, y = xy(row["center_at"])
    radius = number(row["radius"])
    require(radius > 0)
    for key in loop:
        part = curves[key]
        require(part["type"] in ("circle", "arc") and part["construction"] is False)
        a, b = xy(part["center_at"])
        require(close(a, x) and close(b, y) and close(part["radius"], radius))
    return x, y, radius


def plate(sketch):
    plane = sketch["world_plane"]
    require(point(plane["x_dir"]) == (1, 0, 0) and point(plane["y_dir"]) == (0, 1, 0))
    dx, dy, _ = point(plane["origin"])
    curves = {row["id"]: row for row in sketch["curves"]}
    require(len(curves) == len(sketch["curves"]))
    # The material region contains the circular loops. It need not be the
    # largest region when a very large hole leaves only a narrow rim.
    (outer,) = [p for p in sketch["profiles"] if p.get("holes")]
    holes = outer["holes"]
    require(1 <= len(holes) <= 64 and len(sketch["profiles"]) == 1 + len(holes))
    sides = outer["outer_pieces"]
    require(len(sides) == 4)
    corners = []
    for side in sides:
        line = curves[side["curve"]]
        require(line["type"] == "line" and line["construction"] is False)
        x, y = xy(side["start"])
        a, b = xy(side["end"])
        require(close(x, a) != close(y, b))
        corners.append((x + dx, y + dy))
    left, bottom = map(min, zip(*corners))
    right, top = map(max, zip(*corners))
    require(
        all(
            any(close(x, a) and close(y, b) for x, y in corners)
            for a in (left, right)
            for b in (bottom, top)
        )
    )
    circles = []
    for loop in holes:
        x, y, r = circle(loop, curves)
        x, y = x + dx, y + dy
        require(min(x - left, right - x, y - bottom, top - y) > r)
        require(all(math.hypot(x - a, y - b) > r + s for a, b, s in circles))
        circles.append((x, y, r))
    net = number(outer["area_mm2"])
    require(
        net > 0
        and close(
            net,
            (right - left) * (top - bottom)
            - math.fsum(math.pi * r * r for _, _, r in circles),
        )
    )
    return net, circles, (left, bottom, right, top)


def compare(sketch, body, shape):
    net, circles, bounds = plate(sketch)
    diameters = [2 * r for _, _, r in circles]
    x0, y0, z0 = point(body["bbox"]["min"])
    x1, y1, z1 = point(body["bbox"]["max"])
    depth = z1 - z0
    require(depth > 0 and body["name"] == shape["body"] and body["closed"] is True)
    require(all(close(a, b) for a, b in zip(bounds, (x0, y0, x1, y1))))
    faces = shape["faces"]
    require(len(faces) == body["faces"] and all(f["exact"] is True for f in faces))
    planes = [f for f in faces if f["surface_type"] == "plane"]
    walls = [f for f in faces if f["surface_type"] == "cylinder"]
    require(len(planes) == 6 and len(faces) == len(planes) + len(walls))
    caps = [f for f in planes if close(abs(point(f["plane_normal"])[2]), 1)]
    require(
        len(caps) == 2
        and all(
            close(a, b)
            for a, b in zip(sorted(point(f["centroid"])[2] for f in caps), (z0, z1))
        )
    )
    wanted = net * depth
    actual = number(body["volume_mm3"])
    matched = 0
    for f in walls:
        cylinder = f["cylinder"]
        a, b, _ = point(cylinder["origin"])
        require(close(abs(point(cylinder["axis"])[2]), 1))
        match = [
            (x, y, r)
            for x, y, r in circles
            if close(a, x) and close(b, y) and close(cylinder["radius"], r)
        ]
        if len(match) == 1:
            hole = match[0]
            if close(f["area"], 2 * math.pi * hole[2] * depth) and close(
                point(f["centroid"])[2], (z0 + z1) / 2
            ):
                circles.remove(hole)
                matched += 1
    ok = (
        not circles
        and matched == len(walls)
        and close(actual, wanted)
        and all(close(f["area"], net) for f in caps)
    )
    result = {
        "status": "verified" if ok else "mismatch",
        "sketch": sketch["name"],
        "sketch_rectangle_mm": [bounds[2] - bounds[0], bounds[3] - bounds[1]],
        "sketch_hole_diameters_mm": diameters,
        "net_area_mm2": net,
        "measured_thickness_mm": depth,
        "expected_volume_mm3": wanted,
        "measured_volume_mm3": actual,
        "sketch_openings": matched + len(circles),
        "matching_through_walls": matched,
    }
    if ok:
        result["finding"] = (
            "The solid matches the rectangular sketch. Every circular opening has a matching wall through the full thickness. "
            "The measured volume and both end faces agree with the net profile."
        )
    else:
        result["warning"] = (
            "The solid differs from the sketch with the holes open. The sketch alone cannot establish through holes. "
            "Extruding all profiles fills inner loops."
        )
    return result


def cross_check(call, args, measured):
    if measured.get("body_count") != 1:
        return None
    (body,) = measured["bodies"]
    if not body.get("closed") or not 6 <= body["faces"] <= 70:
        return None

    def read(tool, **fields):
        reply = call(tool, **fields)
        require(not reply.get("isError"))
        return json.loads(reply["content"][0]["text"])

    target = {k: args[k] for k in ("document",) if k in args}
    info = read("execute", command="doc.info", params={}, **target)
    key = info["document_id"]
    require(isinstance(key, str) and bool(key))

    def execute(cmd, **params):
        return read("execute", command=cmd, params=params, document=key)

    doc = execute("document.inspect")
    if doc["units"] != "mm" or doc.get("active_sketch") or len(doc["bodies"]) != 1:
        return None
    active = [
        t for t in doc["timeline"] if not t["suppressed"] and not t["rolled_back"]
    ]
    if (
        not active
        or active[-1]["type"] != "ExtrudeFeature"
        or any(t["type"] != "Sketch" for t in active[:-1])
    ):
        return None
    require(
        all(not t.get("error") for t in active)
        and doc["bodies"][0]["name"] == body["name"]
    )
    feature = execute("timeline.inspect", feature=active[-1]["id"])["definition"]
    if feature["operation"] != "new_body":
        return None
    (brief,) = [s for s in doc["sketches"] if s["id"] == feature["sketch"]]
    if not 2 <= brief["profiles"] <= 65 or brief["curves"] > 1024:
        return None
    sketch = execute("sketch.inspect", sketch=brief["id"])
    require(sketch["id"] == brief["id"])
    if not any(p.get("holes") for p in sketch["profiles"]):
        return None
    try:
        shape = read("body_topology", body=body["name"], document=key)
        check = compare(sketch, body, shape)
        require(read("measure", **dict(args, document=key)) == measured)
        require(execute("document.inspect") == doc)
        return check
    except (ValueError, KeyError, IndexError, TypeError, OverflowError, AttributeError):
        return {
            "status": "unverified",
            "warning": "The openings could not be checked against a stable rectangular plate with circular holes. Inspect the model before claiming they are open.",
        }


def describe(call, args, reply):
    """Keep the measurement unchanged if no plate can be identified."""
    if reply.get("isError") or args.get("items"):
        return reply
    try:
        item = reply["content"][0]
        measured = json.loads(item["text"])
        check = cross_check(call, args, measured)
        if check is None or "plate_check" in measured:
            return reply
        data = {"plate_check": check, **measured}
        content = [
            dict(
                item, text=json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            ),
            *reply["content"][1:],
        ]
        result = dict(reply, content=content)
        structured = reply.get("structuredContent")
        if isinstance(structured, dict) and structured.get("result") == measured:
            result["structuredContent"] = dict(structured, result=data)
        return result
    except (
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OverflowError,
        AttributeError,
        EOFError,
        OSError,
    ):
        return reply
