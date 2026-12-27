"""Read-only acceptance checks for the seven sales notebooks."""

import argparse
import json
import re
from pathlib import Path

import nbformat

# Cell count, numeric output, positions whose source must match by persistent ID.
STEPS = [
    (3, [60], []),
    (4, [100], [1, 3, 4]),
    (4, [4, 105], [2, 3]),
    (5, [4, 105, 26.25], [1, 2, 3]),
    (5, [2, 20, 10], [3, 4, 5]),
    (5, [0, 0, 0], [1, 3, 5]),
    (5, [3, 36, 12], [2, 3, 4, 5]),
]


def check(folder, prefix, steps):
    previous = {}
    for stage, (count, values, unchanged) in enumerate(STEPS[:steps], 1):
        path = folder / f"{prefix}{stage:02}.ipynb"
        nb = json.loads(path.read_bytes())
        nbformat.validate(nb)
        cells = nb["cells"]
        assert len(cells) == count, path
        executed = [cell["execution_count"] for cell in cells]
        assert all(type(v) is int and v > 0 for v in executed) and executed == sorted(
            set(executed)
        ), (path, executed)
        assert not any(
            out["output_type"] == "error" for cell in cells for out in cell["outputs"]
        ), path
        text = "".join(
            "".join(out["text"]) for out in cells[-1]["outputs"] if "text" in out
        )
        assert [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", text)] == values, (
            path,
            text,
            values,
        )
        current = {cell["id"]: cell["source"] for cell in cells}
        assert len(current) == count and [
            key for key in current if key in previous
        ] == list(previous), path
        for position in unchanged:
            cell = cells[position - 1]
            assert previous[cell["id"]] == cell["source"], (path, position)
        print(path.name, executed, repr(text), "PASS")
        previous = current


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--prefix", default="sales-")
    parser.add_argument("--steps", type=int, choices=range(1, 8), default=7)
    opts = parser.parse_args()
    if not __debug__:
        raise SystemExit("Run without -O to enable assertions.")
    check(opts.folder, opts.prefix, opts.steps)
