"""Read-only cross-check for incomplete SolidCraft section measurements.

Keep SolidCraft's measurements intact. Only estimate a missing contribution
when the complete, closed solid consists of a stack of rectangular layers.
Use model edges, not a preview, a drawing scale, or a bounding box.
"""

import json
import math
from collections import defaultdict
from itertools import pairwise, product

# SolidCraft can return endpoint discrepancies of a few millionths of a mm
# along a joint. Reject closely spaced levels rather than treating them as one.
EPS = 0.000004
GAP = 0.001
MAX_EDGES = 512
MAX_MISSING = 8


def require(ok):
    if not ok:
        raise ValueError("Section cross-check unavailable")


def number(x):
    require(type(x) in (float, int) and math.isfinite(x) and abs(x) < 1e18)
    return float(x)


def point(v):
    require(isinstance(v, list) and len(v) == 3)
    return tuple(map(number, v))


def close(a, b):
    return math.isclose(number(a), number(b), rel_tol=2e-6, abs_tol=1e-6)


def levels(values):
    groups = []
    for value in sorted(set(values)):
        if not groups or value - groups[-1][0] >= GAP:
            groups.append([value])
        else:
            require(value - groups[-1][0] <= EPS)
            groups[-1].append(value)
    return {value: (group[0] + group[-1]) / 2 for group in groups for value in group}


def vertices(body, edges):
    """Verify every edge and require one incident edge along each axis."""
    require(body["closed"] is True and not body.get("notes"))
    require(body["face_types"] == {"plane": body["faces"]} and body["faces"] >= 6)
    kernel = body["kernel"]
    require(kernel["shells"] == 1 and kernel["faces"] == body["faces"])
    require(12 <= len(edges) == kernel["edges"] == body["edges"] <= MAX_EDGES)
    require({e["index"] for e in edges} == set(range(len(edges))))
    for edge in edges:
        a, b, mid = [point(edge[key]) for key in ("start", "end", "mid")]
        require(math.dist(a, b) >= GAP)
        require(abs(math.dist(a, b) - number(edge["length"])) <= EPS)
        require(all(abs((x + y) / 2 - m) <= EPS for x, y, m in zip(a, b, mid)))
        require(sum(abs(x - y) > EPS for x, y in zip(a, b)) == 1)
    coords = [
        levels(e[k][axis] for e in edges for k in ("start", "end")) for axis in range(3)
    ]
    incidence = defaultdict(list)
    for edge in edges:
        a, b = [
            tuple(table[x] for table, x in zip(coords, edge[k]))
            for k in ("start", "end")
        ]
        (axis,) = [i for i in range(3) if a[i] != b[i]]
        incidence[a].append((axis, b))
        incidence[b].append((axis, a))
    require(len(incidence) == kernel["vertices"] == body["vertices"])
    require(len(incidence) - len(edges) + body["faces"] == 2)
    for links in incidence.values():
        require(sorted(i for i, _ in links) == [0, 1, 2])
    return incidence


def rectangle_area(body, edges, axis, at):
    incidence = vertices(body, edges)
    height = sorted({p[axis] for p in incidence})
    require(all(abs(z - at) >= GAP for z in height))
    require(height[0] < at < height[-1])
    u, v = [i for i in range(3) if i != axis]
    uprights = [
        (a, b)
        for a, links in incidence.items()
        for i, b in links
        if i == axis and a[axis] < b[axis]
    ]
    previous = None
    volume = surface = 0.0
    target = None
    for low, high in pairwise(height):
        # No vertex in the interval. Its section has exactly these corners.
        hits = [(a[u], a[v]) for a, b in uprights if a[axis] <= low and b[axis] >= high]
        require(len(hits) == 4)
        xs, ys = (sorted({p[j] for p in hits}) for j in (0, 1))
        require(len(xs) == len(ys) == 2 and set(hits) == set(product(xs, ys)))
        w, h = xs[1] - xs[0], ys[1] - ys[0]
        require(min(w, h, high - low) >= GAP - EPS)
        area = w * h
        volume += area * (high - low)
        surface += 2 * (w + h) * (high - low)
        if previous is None:
            surface += area
        else:
            px, py, pa = previous
            dx = min(px[1], xs[1]) - max(px[0], xs[0])
            dy = min(py[1], ys[1]) - max(py[0], ys[0])
            require(min(dx, dy) > EPS)
            surface += pa + area - 2 * dx * dy
        previous = (xs, ys, area)
        if low < at < high:
            target = (w, h)
    require(target and previous)
    surface += previous[2]
    require(close(volume, body["volume_mm3"]) and close(surface, body["area_mm2"]))
    w, h = target
    return {
        "body": body["name"],
        "sides_mm": [round(w, 5), round(h, 5)],
        "estimated_area_mm2": float(f"{w * h:.6g}"),
        "checked_layers": len(height) - 1,
    }


def checked_sum(read, args, result):
    # A command can target a tab that is not visible. Keep its document ID
    # for every additional read and reject changes during the check.
    doc = {k: args[k] for k in ["document"] if k in args}
    missing = [x["body"] for x in result["unmeasured"]]
    known = [x["body"] for x in result["bodies"]]
    require(1 <= len(missing) <= MAX_MISSING)
    require(len(set(missing + known)) == len(missing + known))
    subtotal = number(result["area_mm2"])
    require(
        subtotal >= 0
        and close(subtotal, math.fsum(number(b["area_mm2"]) for b in result["bodies"]))
    )
    normal = point(result["normal"])
    (axis,) = [i for i, x in enumerate(normal) if x != 0.0]
    require(abs(normal[axis]) == 1.0)
    at = point(result["origin"])[axis]

    def inspect():
        return read(
            "inspect_design", measure=True, timeline=False, sketches=False, **doc
        )

    design = inspect()
    require(design["units"] == "mm" and type(design["revision"]) is int)
    by_name = {b["name"]: b for b in design["bodies"]}
    require(
        len(by_name) == len(design["bodies"]) and set(missing + known) <= by_name.keys()
    )
    require(read("execute", **args) == result)
    checks = []
    for name in missing:
        body = by_name[name]
        require(body["closed"] is True and 12 <= body["edges"] <= MAX_EDGES)
        require(body["face_types"] == {"plane": body["faces"]})
        shape = read("execute", command="model.edges", params={"body": name}, **doc)
        require(shape["body"] == name)
        checks.append(rectangle_area(body, shape["edges"], axis, at))
    require(inspect() == design)
    return {
        "method": "Crossing edges define one rectangle per layer. Checked each missing body's integrated volume and surface area against the model.",
        "revision": design["revision"],
        "estimated_bodies": checks,
        "estimated_sum_mm2": float(
            format(
                subtotal + math.fsum(row["estimated_area_mm2"] for row in checks), ".6g"
            )
        ),
        "scope": "Sum of body areas, counting overlaps separately. An independent estimate, not an exact kernel result.",
    }


def describe(call, args, reply):
    """Preserve all native fields and add a clear status to partial results."""
    if reply.get("isError"):
        return reply
    try:
        item = reply["content"][0]
        result = json.loads(item["text"])
    except (TypeError, KeyError, IndexError, ValueError):
        return reply
    if not isinstance(result, dict) or not result.get("unmeasured"):
        return reply
    note = {
        "section_status": "partial",
        "warning": "area_mm2 counts only measured bodies. Name the omitted bodies and report the subtotal. Do not edit the design or infer a total from bounds.",
    }
    try:

        def read(tool, **params):
            answer = call(tool, **params)
            require(not answer.get("isError"))
            return json.loads(answer["content"][0]["text"])

        note["independent_check"] = checked_sum(read, args, result)
        note["warning"] += " Report the independent estimated sum separately."
    except (TypeError, KeyError, ValueError, IndexError, OverflowError, AttributeError):
        note["warning"] += " The total could not be verified. Report it as unknown."
    enriched = {**note, **result}
    content = [
        dict(item, text=json.dumps(enriched, ensure_ascii=False, indent=2)),
        *reply["content"][1:],
    ]
    return dict(reply, content=content)
