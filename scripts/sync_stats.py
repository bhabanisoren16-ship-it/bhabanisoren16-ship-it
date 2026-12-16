"""Fetch fresh profile SVG cards, sync matching live totals, and bump README cache version."""

from __future__ import annotations

import datetime as dt
import json
import os
import pathlib
import re
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS_DIR = ROOT / "assets"
README_PATH = ROOT / "README.md"
USERNAME = "bhabanisoren16-ship-it"

CARDS: dict[str, str] = {
    "stats.svg": (
        "https://github-stats-extended.vercel.app/api"
        f"?username={USERNAME}&show_icons=true&theme=github_dark&hide_border=true&count_private=true"
    ),
    "top-langs.svg": (
        "https://github-stats-extended.vercel.app/api/top-langs/"
        f"?username={USERNAME}&layout=compact&theme=github_dark&hide_border=true"
    ),
    "streak.svg": (
        "https://streak-stats.demolab.com"
        f"?user={USERNAME}&theme=github-dark-blue&hide_border=true"
    ),
    "activity-graph.svg": (
        "https://github-readme-activity-graph.ashutosh-dwivedi0710.workers.dev/graph"
        f"?username={USERNAME}&theme=github-dark"
    ),
}

RAW_URL_PATTERN = re.compile(
    rf"(https://raw\.githubusercontent\.com/{USERNAME}/{USERNAME}/main/assets/"
    r"(?:stats|top-langs|streak|activity-graph)\.svg\?v=)\d+"
)


def fetch_url(url: str) -> bytes | None:
    """Fetch URL bytes with a standard user-agent, returning None on error."""
    req = urllib.request.Request(url, headers={"User-Agent": "github-profile-sync/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            if resp.status != 200:
                print(f"Skipping {url}: HTTP {resp.status}")
                return None
            return resp.read()
    except (urllib.error.URLError, TimeoutError) as exc:
        print(f"Skipping {url}: {exc}")
        return None


def fetch_svg(url: str, version: str) -> bytes | None:
    """Download an SVG and return its bytes if valid, otherwise None."""
    full_url = f"{url}&v={version}"
    data = fetch_url(full_url)
    if data is None:
        return None
    text = data.decode("utf-8", errors="ignore")
    if "<svg" not in text or "</svg>" not in text:
        print(f"Skipping {full_url}: response is not a valid SVG")
        return None
    return data


def fetch_graphql_contributions(token: str) -> str | None:
    """Query GitHub GraphQL API with a user PAT to include private contributions."""
    query = (
        "query($login: String!) { "
        "user(login: $login) { contributionsCollection { contributionCalendar { totalContributions } } } "
        "}"
    )
    payload = json.dumps({"query": query, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "github-profile-sync/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        total = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"]
        return str(total)
    except (urllib.error.URLError, TimeoutError, KeyError, TypeError, ValueError) as exc:
        print(f"GraphQL lookup failed, falling back to public calendar: {exc}")
        return None


def extract_total_contributions(streak_svg: bytes | None) -> str | None:
    """Read live Total Contributions from PAT GraphQL, public GitHub calendar, or streak SVG."""
    token = os.environ.get("GH_METRICS_TOKEN", "").strip()
    if token:
        total = fetch_graphql_contributions(token)
        if total:
            return total

    cal_bytes = fetch_url(f"https://github.com/users/{USERNAME}/contributions")
    if cal_bytes:
        cal_text = cal_bytes.decode("utf-8", errors="ignore")
        match = re.search(r"([\d,]+)\s+contributions\s+in the last year", cal_text)
        if match:
            return match.group(1)

    if streak_svg:
        streak_text = streak_svg.decode("utf-8", errors="ignore")
        match = re.search(
            r"<!-- Total Contributions big number -->.*?<text[^>]*>\s*([\d,]+)\s*</text>",
            streak_text,
            re.DOTALL,
        )
        if match:
            return match.group(1)
    return None


def sync_streak_svg(streak_svg: bytes, total_contributions: str | None) -> bytes:
    """Ensure streak.svg displays the live GitHub contribution total."""
    if not total_contributions:
        return streak_svg
    text = streak_svg.decode("utf-8", errors="ignore")
    updated = re.sub(
        r"(<!-- Total Contributions big number -->.*?<text[^>]*>\s*)([\d,]+)(\s*</text>)",
        rf"\g<1>{total_contributions}\g<3>",
        text,
        count=1,
        flags=re.DOTALL,
    )
    return updated.encode("utf-8")


def enrich_stats_svg(stats_svg: bytes, total_contributions: str | None) -> bytes:
    """Add Total Contributions row to stats.svg so it matches Streak and GitHub calendar."""
    if not total_contributions:
        return stats_svg
    text = stats_svg.decode("utf-8", errors="ignore")
    if 'data-testid="total-contributions"' in text:
        return stats_svg

    row_markup = (
        '<g transform="translate(0, 125)">\n'
        '    <g class="stagger" style="animation-delay: 1200ms" transform="translate(25, 0)">\n'
        '    <svg data-testid="icon" class="icon" viewBox="0 0 16 16" version="1.1" width="16" height="16">\n'
        '      <path fill-rule="evenodd" d="M8 16c3.314 0 6-2 6-5.5 0-1.5-.5-4-2.5-6 .25 1.5-1.25 2-1.25 2C11 4 9 .5 6 0c.357 2 .5 4-2 6-1.25 1-2 2.729-2 4.5C2 14 4.686 16 8 16zm0-1c-1.657 0-3-1-3-2.75 0-.75.25-2 1.25-3C6.125 10 7 10.5 7 10.5c-.375-1.25.5-3.25 2-3.5-.179 1-.25 2 1 3 .625.5 1 1.364 1 2.25C11 14 9.657 15 8 15z"/>\n'
        "    </svg>\n"
        '      <text class="stat  bold" x="25" y="12.5">Total Contributions:</text>\n'
        '      <text\n'
        '        class="stat  bold"\n'
        '        x="224.01"\n'
        '        y="12.5"\n'
        '        data-testid="total-contributions"\n'
        f"      >{total_contributions}</text>\n"
        "    </g>\n"
        "  </g>"
    )

    updated = text.replace('height="195"', 'height="220"', 1)
    updated = updated.replace('viewBox="0 0 467 195"', 'viewBox="0 0 467 220"', 1)
    updated = updated.replace('transform="translate(390.5, 47.5)"', 'transform="translate(390.5, 60)"', 1)
    updated = re.sub(
        r"(<desc[^>]*>.*?)(</desc>)",
        rf"\1, Total Contributions: {total_contributions}\2",
        updated,
        count=1,
        flags=re.DOTALL,
    )
    anchor = "</g>\n    </svg>\n  \n        </g>"
    if anchor in updated:
        updated = updated.replace(anchor, f"</g>{row_markup}\n    </svg>\n  \n        </g>", 1)
    else:
        return stats_svg

    return updated.encode("utf-8")


def main() -> None:
    """Sync all SVG cards into assets/ and bump cache version in README.md if changed."""
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    version = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d%H%M%S")
    fetched: dict[str, bytes] = {}

    for filename, url in CARDS.items():
        data = fetch_svg(url, version)
        if data is not None:
            fetched[filename] = data

    streak_data = fetched.get("streak.svg")
    if streak_data is None and (ASSETS_DIR / "streak.svg").exists():
        streak_data = (ASSETS_DIR / "streak.svg").read_bytes()

    total_contributions = extract_total_contributions(streak_data)

    if "streak.svg" in fetched:
        fetched["streak.svg"] = sync_streak_svg(fetched["streak.svg"], total_contributions)

    if "stats.svg" in fetched:
        fetched["stats.svg"] = enrich_stats_svg(fetched["stats.svg"], total_contributions)

    any_changed = False
    for filename, data in fetched.items():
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
