"""Verify the Sea Glass download, or build a new ZIP at an unused path."""

import argparse
import hashlib
import io
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().with_name("Sea-Glass")
DOWNLOAD = ROOT.with_suffix(".zip")
FILES = {
    "index.html", "workshop.js", "workshop.css", "verify.js", "README.md",
    "SeaGlass.mcraft", "recipe.json", "Try this.txt", "Reference/Amber.mcmat",
    *(f"Reference/{finish}.{ext}" for finish in ("Polished", "Frosted", "Amber")
      for ext in ("png", "tcraft")),
}


def package():
    # Only the original examples belong here. Never pick up a user's working copies.
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as archive:
        for name in sorted(FILES):
            source = ROOT / name
            if source.resolve() != source or not source.is_file():
                raise ValueError(f"Missing or linked file {name}")
            info = zipfile.ZipInfo(f"{ROOT.name}/{name}", date_time=(2027, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, source.read_bytes())
    return buf.getvalue()


def verify(path):
    blob = path.read_bytes()
    if blob != package():
        raise ValueError("The download and the original examples differ")
    with zipfile.ZipFile(io.BytesIO(blob)) as archive:
        if set(archive.namelist()) != {f"{ROOT.name}/{name}" for name in FILES}:
            raise ValueError("Unexpected download contents")
        for name in FILES:
            if archive.read(f"{ROOT.name}/{name}") != (ROOT / name).read_bytes():
                raise ValueError(f"Different contents for {name}")
    print(f"Verified {len(FILES)} files in {path.name} · SHA-256 {hashlib.sha256(blob).hexdigest()}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, metavar="NEW_ZIP")
    args = parser.parse_args()
    if args.build:
        blob = package()
        with args.build.open("xb") as stream:
            stream.write(blob)
    verify(args.build or DOWNLOAD)
