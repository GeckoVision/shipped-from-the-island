"""Build after-demo-day/data/site.json from the team reads of 26 Nov 2026.

    python3 scripts/build_after_demo_day.py INPUT_DIR

INPUT_DIR holds the read files, which stay outside this repository:
teams.csv (the event's project list), x_posts.csv (X, source 1), x_elfa.csv (X, source 2),
github.csv (public code), website.csv (landing pages) and onchain.csv (team wallets).

Only project-level values reach site.json: team name, domain, X handle and the reads.
No wallet, no person, no email, no code link (some code links sit under a personal account).
On-chain appears as one aggregate over teams; a group under 5 is "fewer than 5".

Standard library only. No network.
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "after-demo-day" / "data" / "site.json"
LOGOS = ROOT / "assets" / "logos"
SINCE = "2026-11-12"
READ = "26 Nov 2026"
MIN_GROUP = 5
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

# The Gecko dataset this page describes, counted from its owner export on 26 Nov 2026.
DATASET = {"name": "v5-monday-note", "version": 1, "subjects": 18, "filled": 127, "no_data": 17,
           "written": "2026-11-26"}


def load(folder: Path, name: str, key: str) -> dict[str, dict[str, str]]:
    path = folder / name
    if not path.exists():
        return {}
    with path.open(newline="") as f:
        return {row[key].lower(): row for row in csv.DictReader(f)}


def num(value: object) -> int:
    try:
        return int(float(str(value or 0)))
    except ValueError:
        return 0


def day(iso: str) -> str:
    if len(iso) < 10:
        return ""
    return f"{int(iso[8:10])} {MONTHS[int(iso[5:7]) - 1]}" + (f" {iso[:4]}" if iso[:4] != "2026" else "")


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def small(n: int) -> int | str:
    return n if n >= MIN_GROUP else "fewer than 5"


def x_cell(handle: str, sc: dict | None, el: dict | None) -> dict:
    """The team's own posts since 12 Nov: the larger of two sources' counts, a lower bound."""
    sc_read = bool(sc and num(sc["posts_returned"]))
    # a large account answers with its top posts, not its latest: no recency read from it
    sc_top = bool(sc_read and num(sc["posts_returned"]) >= 20 and sc["oldest"] < "2026-01-01")
    el_read = bool(el and el.get("status") == "200")
    sc_n = num(sc["posts_since"]) if sc_read and not sc_top else 0
    el_n = num(el["original"]) if el_read else 0  # posts and quotes; reposts and notes left out
    n = max(sc_n, el_n)
    last = sc["last_post"] if sc_read and not sc_top else ""
    names = " and ".join(name for name, ok in (("Scrape Creators", sc_read), ("Elfa", el_read)) if ok)
    src = f"@{handle}, own posts, {names}, read {READ}"
    if not (sc_read or el_read):
        return {"seen": False, "text": "not seen: account not read", "src": ""}
    if n:
        text = f"at least {plural(n, 'own post')} since 12 Nov" + (f", last {day(last)}" if last >= SINCE else "")
        return {"seen": True, "text": text, "src": src}
    if sc_top:
        return {"seen": False, "text": "not seen: one source returned top posts, not the latest", "src": src}
    if sc_read and el_read:
        tail = f"; last own post seen {day(last)}" if last else ""
        return {"seen": False, "text": f"not seen since 12 Nov: neither source returned an own post{tail}", "src": src}
    return {"seen": False, "text": "not seen: only one source answered", "src": src}


def code_cell(link: str, gh: dict | None) -> dict:
    if not link:
        return {"seen": False, "text": "not seen: no code link published", "src": "the event's project list"}
    if not gh or gh.get("note", "").startswith("not readable"):
        return {"seen": False, "text": "not seen: link private or moved", "src": f"GitHub public API, read {READ}"}
    commits = num(gh["commits_since"])
    pushed = gh["last_push"] >= SINCE
    org = gh["kind"] == "organisation"
    capped = "10 most recent" in gh.get("note", "")
    scope = (f"10 of {gh['repos_active']} active repos" if capped else f"{gh['repos_active']} repos") if org else "1 repo"
    src = f"GitHub public API, {scope}, main branch, read {READ}"
    if commits:
        text = f"{'at least ' if capped or commits >= 100 else ''}{plural(commits, 'commit')} since 12 Nov, last push {day(gh['last_push'])}"
    elif pushed:
        text = f"pushed {day(gh['last_push'])}, no commit on the main branch"
    else:
        text = f"not seen since 12 Nov: last push {day(gh['last_push'])}"
    return {"seen": bool(commits or pushed), "text": text, "src": src}


def web_cell(web: dict | None) -> dict:
    src = f"landing page reader, read {READ}"
    if web and web.get("product_profile_status") in ("fresh", "repaired"):
        return {"seen": True, "text": f"landing page read {day('2026-11-26')}", "src": src}
    if web:
        return {"seen": False, "text": "not seen: the reader returned no text for this page", "src": src}
    return {"seen": False, "text": "not seen: page not read", "src": ""}


def logo(domain: str) -> str:
    for ext in ("png", "svg", "ico"):
        if (LOGOS / f"{domain}.{ext}").exists():
            return f"{domain}.{ext}"
    return ""


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    folder = Path(argv[1]).expanduser()
    with (folder / "teams.csv").open(newline="") as f:
        teams = list(csv.DictReader(f))
    xposts = load(folder, "x_posts.csv", "handle")
    elfa = load(folder, "x_elfa.csv", "handle")
    github = load(folder, "github.csv", "domain")
    website = load(folder, "website.csv", "domain")
    onchain = load(folder, "onchain.csv", "domain")

    rows = []
    for team in sorted(teams, key=lambda t: t["team"].lower()):
        handle = team["x_handle"].strip()
        rows.append({
            "team": team["team"],
            "domain": team["domain"],
            "x_handle": handle,
            "logo": logo(team["domain"]),
            "x": x_cell(handle, xposts.get(handle.lower()), elfa.get(handle.lower())),
            "code": code_cell(team["github"].strip(), github.get(team["domain"].lower())),
            "website": web_cell(website.get(team["domain"].lower())),
        })

    # on-chain: teams only, never a per-team cell
    read = [o for o in onchain.values() if num(o["wallets_in_dataset"])]
    active = [o for o in read if num(o["tx_since"])]
    onchain_agg = {
        "teams_read": small(len(read)),
        "teams_with_tx": small(len(active)),
        "teams_without_tx": small(len(read) - len(active)),
        "share_with_tx_pct": round(100 * len(active) / len(read) / 5) * 5 if len(read) >= MIN_GROUP else None,
        "window": "12 to 25 Nov 2026",
        "src": "wallets listed for each team in the event's project records; Solana stablecoin activity read through Helius "
               "to 25 Nov 2026, Gecko dataset islanddao-after-event-2",
    }
    site = {
        "built_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "read": READ,
        "since": SINCE,
        "teams": len(rows),
        "figures": {
            "x_seen": small(sum(r["x"]["seen"] for r in rows)),
            "code_seen": small(sum(r["code"]["seen"] for r in rows)),
            "website_read": small(sum(r["website"]["seen"] for r in rows)),
            "code_links": sum(bool(t["github"].strip()) for t in teams),
        },
        "onchain": onchain_agg,
        "dataset": DATASET,
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(site, indent=1, ensure_ascii=False) + "\n")
    f = site["figures"]
    print(f"teams {len(rows)}: X seen {f['x_seen']}, code seen {f['code_seen']}, website read {f['website_read']}")
    print(f"on-chain: {onchain_agg['teams_with_tx']} of {onchain_agg['teams_read']} teams read "
          f"(~{onchain_agg['share_with_tx_pct']}%), without {onchain_agg['teams_without_tx']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
