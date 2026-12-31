"""Check the selected Craft servers in a staged Linux launcher without starting them."""

import argparse
import json
import runpy
import tomllib
from pathlib import Path


def verify(folder: Path):
    launcher = runpy.run_path(str(folder / "launch.py"))["arguments"]
    profiles = json.loads((folder / "profiles.json").read_bytes())
    apps = {name: value for name, value in profiles.items() if "craft_session" in value}
    if not apps:
        raise ValueError("Expected a Linux launcher with managed Craft profiles")

    def selection(server, profile, flags):
        args = launcher(
            "qcodex-" + server.removesuffix("craft"),
            [*flags, "exec"],
            {server: profile},
        )
        settings = [tomllib.loads(a) for a in args[1:-1:2]]
        servers = {k: v for item in settings for k, v in item.get("mcp_servers", {}).items()}
        if set(servers) != {server}:
            raise ValueError(f"{server} selected unexpected servers")
        return servers[server]

    for server, profile in apps.items():
        for flag in ([], ["--headless"], ["--full-tools"], ["--ask"], ["--no-examples"]):
            for explicit in (None, False, True):
                data = dict(profile)
                if explicit is None:
                    data.pop("required", None)
                else:
                    data["required"] = explicit
                result = selection(server, data, flag)
                if result.get("required") is not (explicit is not False):
                    raise ValueError(f"Unexpected readiness setting for {server} {flag}")
                if flag == ["--ask"] and result.get("default_tools_approval_mode") != "prompt":
                    raise ValueError(f"Approval override changed for {server}")
    print(f"Readiness defaults and overrides passed for {len(apps)} Craft profiles.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Trusted directory containing launch.py and profiles.json")
    verify(parser.parse_args().folder.resolve(strict=True))
