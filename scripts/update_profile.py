#!/usr/bin/env python3
"""Refresh the open source section of the profile README from GitHub's public data.

Lists merged pull requests to other people's projects with at least MIN_STARS stars.
A friendlier description can be added per pull request in descriptions.json;
without one, the pull request title is used.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

USER = "nirravv"
SKIP_OWNERS = {"nirravv", "neortal-technologies"}
MIN_STARS = 500
ROOT = Path(__file__).resolve().parent.parent
README = ROOT / "README.md"
STATS = ROOT / "assets" / "stats.svg"
START = "<!-- contributions:start -->"
END = "<!-- contributions:end -->"


def api(path):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-updater"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    request = urllib.request.Request("https://api.github.com" + path, headers=headers)
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def merged_pull_requests():
    query = f"author:{USER} is:pr is:merged is:public -user:{USER}"
    items, page = [], 1
    while True:
        data = api("/search/issues?" + urllib.parse.urlencode({"q": query, "per_page": 100, "page": page}))
        if data.get("incomplete_results"):
            sys.exit("GitHub returned partial results; leaving the README as it is.")
        items += data["items"]
        if len(items) >= data["total_count"] or not data["items"]:
            return items
        page += 1


def clean(text):
    for old, new in (("|", "\\|"), ("<", "&lt;"), (">", "&gt;"), ("[", "("), ("]", ")")):
        text = text.replace(old, new)
    return text


def from_title(title):
    text = re.sub(r"^\s*(\[[^\]]*\]\s*|[\w./-]+(\([^)]*\))?!?:\s+)", "", title).strip() or title
    return clean(text[0].upper() + text[1:])


def short(stars):
    return f"{stars // 1000}k+" if stars >= 1000 else str(stars)


def stats_svg(numbers):
    cells = []
    for index, (value, label) in enumerate(numbers):
        x = 200 + index * 400
        cells.append(
            f'<text x="{x}" y="66" font-size="44" font-weight="700" fill="#f8fafc">{value}</text>'
            f'<text x="{x}" y="100" font-size="18" fill="#94a3b8">{label}</text>'
        )
    label = ", ".join(f"{value} {name}" for value, name in numbers)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="128" viewBox="0 0 1200 128" '
        f'role="img" aria-label="{label}">'
        '<rect width="1200" height="128" rx="16" fill="#0f172a"/>'
        '<path d="M400 34v60M800 34v60" stroke="#334155" stroke-width="2"/>'
        '<g text-anchor="middle" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', '
        "Helvetica, Arial, sans-serif\">" + "".join(cells) + "</g></svg>\n"
    )


def main():
    described = json.loads((ROOT / "scripts" / "descriptions.json").read_text(encoding="utf-8"))
    projects = {}
    for item in merged_pull_requests():
        name = item["repository_url"].split("/repos/")[1]
        if name.split("/")[0].lower() in SKIP_OWNERS:
            continue
        if name not in projects:
            projects[name] = {"stars": api("/repos/" + name)["stargazers_count"], "pulls": []}
        projects[name]["pulls"].append(item)
    projects = {name: p for name, p in projects.items() if p["stars"] >= MIN_STARS}
    if not projects:
        sys.exit("No merged pull requests found; leaving the README as it is.")

    ordered = sorted(projects.items(), key=lambda entry: -entry[1]["stars"])
    rows = []
    for name, project in ordered:
        pulls = sorted(project["pulls"], key=lambda pull: -pull["number"])
        changes, links = [], []
        for pull in pulls:
            key = f"{name}#{pull['number']}"
            changes.append(described.get(key) or from_title(pull["title"]))
            links.append(f"[#{pull['number']}]({pull['html_url']})")
        owner, repo = name.split("/")
        rows.append(
            f'| <img src="https://github.com/{owner}.png?size=64" width="32" alt="" /> | '
            f"[**{repo}**](https://github.com/{name})<br/>⭐ {short(project['stars'])} | "
            f"{'<br/><br/>'.join(changes)} | {'<br/><br/>'.join(links)} |"
        )

    count = sum(len(p["pulls"]) for p in projects.values())
    stars = sum(p["stars"] for p in projects.values())
    numbers = [
        (count, "merged pull requests"),
        (len(projects), "open source projects"),
        (short(stars), "combined GitHub stars"),
    ]
    alt = ", ".join(f"{value} {name}" for value, name in numbers)
    block = "\n".join(
        [
            START,
            f'<p align="center"><img src="assets/stats.svg" width="100%" alt="{alt}" /></p>',
            "",
            "| | Project | What I changed | Merged |",
            "| :---: | --- | --- | --- |",
            *rows,
            END,
        ]
    )
    text = README.read_text(encoding="utf-8")
    if text.count(START) != 1 or text.count(END) != 1:
        sys.exit("README markers are missing; nothing changed.")
    before, rest = text.split(START)
    after = rest.split(END)[1]
    STATS.write_text(stats_svg(numbers), encoding="utf-8")
    README.write_text(before + block + after, encoding="utf-8")
    print(alt)


if __name__ == "__main__":
    main()
