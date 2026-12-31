#!/usr/bin/python3 -I
"""Choose a public guide in the local browser and use it in a new desktop session."""

import argparse
import hashlib
import json
import mimetypes
import secrets
import sys
import time
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import public_guides as guides

MANIFEST = "46707e705657017d75523aa952304e1e7ee4601090bcbe4bc678115f588ba15a"
CHECKED_PDF_MANIFEST = (
    "361c20942cd49b007d8cb6ab1ce66e42093a0e3012f316f35ee61e1d9d28990e"
)
DEFAULT_IDLE = 30 * 60


def files():
    manifest = (guides.SITE / "SHA256SUMS").read_bytes()
    digest = hashlib.sha256(manifest).hexdigest()
    if digest not in (MANIFEST, CHECKED_PDF_MANIFEST):
        raise ValueError("Use the QCodex manager package matching this desktop release")
    paths = {"SHA256SUMS": digest}
    for row in manifest.decode().splitlines():
        checksum, name = row.split("  ", 1)
        paths[name] = checksum
    return paths


def app_script(original, profile):
    # The standalone ZIP still supports file://. Only this short-lived, local
    # view has an Apply button and a desktop settings endpoint.
    seed = {
        app: item["id"] if item else "off" for app, item in profile["selection"].items()
    }
    text = original.decode()
    changes = [
        ("prefs=state.prefs||{}", "prefs=" + json.dumps(seed)),
        (
            "Save choices in this browser. Export them to use with the local launcher. Changing a choice here leaves the live KSU service unchanged.",
            "Apply your choices to new desktop sessions. The paired PDF guide uses both the CADCraft and SolidCraft choices. Your account and current chat stay unchanged.",
        ),
        (
            "+btn('Reset choices','','reset')",
            "+'<div class=\"wrap\">'+btn('Reset choices','','reset')+btn('Apply to QCodex','','apply','dark')+'</div>'",
        ),
        ("'Choice saved on this device'", "'Choice ready. Apply it in Manage.'"),
        ("'Starter guides restored'", "'Apply to restore starter guides.'"),
        ("'Selected for '+x.name", "'Apply in Manage to use this guide.'"),
        ("function profileExport(){", "function profileData(){"),
        (
            "exportFile('qcodex-guides.json',{schema:1,selection})",
            "return {schema:1,selection}",
        ),
        (
            "case 'export':if(DATA.admin)profileExport();break;",
            "case 'export':exportFile('qcodex-guides.json', profileData());break;\n  case 'apply':applyChoices(el);break;",
        ),
    ]
    for a, b in changes:
        if text.count(a) != 1:
            raise ValueError("Unexpected manager template")
        text = text.replace(a, b)
    return (
        text
        + """
async function applyChoices(button) {
 const profile=JSON.stringify(profileData());
 button.disabled=true;
 try {
  const response=await fetch('./preferences',{
   method:'POST',redirect:'error',credentials:'omit',
   headers:{'Content-Type':'application/json','X-QCodex-Local':'1'},
   body:profile
  });
  if (!response.ok) throw new Error();
  toast(profile===JSON.stringify(profileData())
   ? 'Applied to new QCodex sessions'
   : 'Earlier choices applied. Apply again to save your changes.');
 } catch {
  toast('Could not save. Reopen QCodex Examples or export your choices.');
 } finally { button.disabled=false; }
}
"""
    ).encode()


class View(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(8)

    def reply(self, status, body=b"", content_type="text/plain"):
        self.send_response(status)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if body:
            self.wfile.write(body)

    def path_key(self):
        if self.headers.get_all("Host") != [self.server.address]:
            return None
        if not self.path.startswith(self.server.prefix):
            return None
        return unquote(self.path[len(self.server.prefix) :]) or "index.html"

    def do_GET(self):
        name = self.path_key()
        if name not in self.server.allowed:
            return self.reply(HTTPStatus.NOT_FOUND)
        try:
            blob = (guides.SITE / name).read_bytes()
            if hashlib.sha256(blob).hexdigest() != self.server.allowed[name]:
                raise ValueError("Changed library file")
            if name == "index.html":
                blob = blob.replace(
                    b"</head>", b'<link rel="icon" href="data:,"></head>'
                )
            if name == "style.css":
                blob += (
                    b'.intro .btn[data-action="apply"]{background:#baf48c;color:#103d35;border-color:#baf48c}'
                    b'.intro .btn[data-action="apply"]:hover{background:#d4ffab}'
                    b".intro .wrap{flex-shrink:0;max-width:100%}"
                )
            if name == "app.js":
                blob = app_script(blob, guides.load(self.server.items))
        except (OSError, ValueError):
            return self.reply(HTTPStatus.CONFLICT, b"Library or profile changed")
        self.server.touched = time.monotonic()
        media = {
            ".js": "text/javascript",
            ".html": "text/html",
            ".css": "text/css",
        }.get(
            Path(name).suffix,
            mimetypes.guess_type(name)[0] or "application/octet-stream",
        )
        self.reply(HTTPStatus.OK, blob, media)

    def do_POST(self):
        if (
            self.path_key() != "preferences"
            or self.headers.get_all("Origin") != ["http://" + self.server.address]
            or self.headers.get_all("X-QCodex-Local") != ["1"]
            or self.headers.get_content_type() != "application/json"
            or "Transfer-Encoding" in self.headers
            or len(self.headers.get_all("Content-Length", [])) != 1
        ):
            return self.reply(HTTPStatus.FORBIDDEN)
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= guides.MAX_PROFILE_BYTES:
                raise ValueError("Bad length")
            data = self.rfile.read(size)
            if len(data) != size:
                raise ValueError("Incomplete settings")
            guides.save(data, self.server.items)
        except ValueError:
            return self.reply(HTTPStatus.BAD_REQUEST)
        except OSError:
            return self.reply(HTTPStatus.INTERNAL_SERVER_ERROR)
        self.server.touched = time.monotonic()
        self.reply(HTTPStatus.NO_CONTENT)


class LocalView(ThreadingHTTPServer):
    def __init__(self):
        self.items = guides.catalog()
        self.allowed = files()
        app_script((guides.SITE / "app.js").read_bytes(), guides.load(self.items))
        super().__init__(("127.0.0.1", 0), View)
        self.address = f"127.0.0.1:{self.server_port}"
        self.prefix = "/" + secrets.token_urlsafe(28) + "/"
        self.url = "http://" + self.address + self.prefix
        self.timeout = 2
        self.touched = time.monotonic()

    def serve_locally(self):
        while time.monotonic() - self.touched < DEFAULT_IDLE:
            self.handle_request()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--manage", action="store_true", help="Open desktop guide preferences"
    )
    modes.add_argument("--list", action="store_true", help="Show selected guides")
    modes.add_argument(
        "--import", dest="profile", type=Path, help="Use an exported profile"
    )
    modes.add_argument("--reset", action="store_true", help="Restore starter guides")
    args = parser.parse_args()
    items = guides.catalog()
    if args.profile or args.reset:
        data = (
            guides.read_profile(args.profile, items)
            if args.profile
            else guides.defaults(items)
        )
        guides.save(json.dumps(data).encode(), items)
        print("New single-app QCodex sessions will use these choices.")
    elif args.list:
        for app, choice in sorted(guides.load(items)["selection"].items()):
            print(f"{app:16s} {choice['id'] if choice else 'off'}")
    else:
        with LocalView() as view:
            target = view.url + ("#manage" if args.manage else "#examples")
            if not webbrowser.open(target):
                print("Open this temporary address on this machine", target, flush=True)
            view.serve_locally()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
    except (ValueError, OSError) as exc:
        sys.exit(f"Could not open QCodex Examples. {exc}")
