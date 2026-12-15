"""Fetch fresh profile SVG cards and update README cache-busting versions."""

from __future__ import annotations

import datetime as dt
import pathlib
import re
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
README_PATH = ROOT / "README.md"

CARDS: dict[str, str] = {
    "stats.svg": (
        "https://github-stats-extended.vercel.app/api"
        "?username=bhabanisoren16-ship-it&show_icons=true&theme=github_dark&hide_border=true"
    ),
    "top-langs.svg": (
        "https://github-stats-extended.vercel.app/api/top-langs/"
        "?username=bhabanisoren16-ship-it&layout=compact&theme=github_dark&hide_border=true"
    ),
    "streak.svg": (
        "https://streak-stats.demolab.com"
        "?user=bhabanisoren16-ship-it&theme=github-dark-blue&hide_border=true"
    ),
    "activity-graph.svg": (
        "https://github-readme-activity-graph.ashutosh-dwivedi0710.workers.dev/graph"
        "?username=bhabanisoren16-ship-it&theme=github-dark"
    ),
}

RAW_URL_PATTERN = re.compile(
    r"(https://raw\.githubusercontent\.com/bhabanisoren16-ship-it/bhabanisoren16-ship-it/main/assets/"
    r"(?:stats|top-langs|streak|activity-graph)\.svg\?v=)\d+"
)


def fetch_svg(url: str, version: str) -> bytes | None:
    """Download an SVG and return its bytes if valid, otherwise None."""
    full_url = f"{url}&v={version}"
    req = urllib.request.Request(full_url, headers={"User-Agent": "github-profile-sync/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            if resp.status != 200:
                print(f"Skipping {full_url}: HTTP {resp.status}")
                return None
            data = resp.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"Skipping {full_url}: {exc}")
        return None

    text = data.decode("utf-8", errors="ignore")
    if "<svg" not in text or "</svg>" not in text:
        print(f"Skipping {full_url}: response is not a valid SVG")
        return None
    return data


def main() -> None:
    """Sync all SVG cards into assets/ and bump cache version in README.md if changed."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    version = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    any_changed = False

    for filename, url in CARDS.items():
        data = fetch_svg(url, version)
        if data is None:
            continue
        target = ASSETS_DIR / filename
        if target.exists() and target.read_bytes() == data:
            continue
        target.write_bytes(data)
        any_changed = True
        print(f"Updated {target.relative_to(ROOT)}")

    if any_changed and README_PATH.exists():
        content = README_PATH.read_text(encoding="utf-8")
        updated = RAW_URL_PATTERN.sub(rf"\g<1>{version}", content)
        if updated != content:
            README_PATH.write_text(updated, encoding="utf-8")
            print(f"Bumped README.md asset version to {version}")


if __name__ == "__main__":
    main()
