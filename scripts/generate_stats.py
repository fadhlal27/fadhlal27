import html
import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone

USERNAME = os.environ.get("GH_USERNAME", "fadhlal27")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
PALETTE = ["#1F5E3B", "#B3262A", "#D9B24C", "#E28895", "#EFE7D6", "#A6947E"]


def http_json(url: str, payload: dict | None = None) -> dict:
    headers = {
        "User-Agent": f"{USERNAME}-stats-generator",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_via_graphql() -> dict:
    query = """
    query($login: String!) {
      user(login: $login) {
        followers { totalCount }
        repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
          totalCount
          nodes {
            name
            stargazerCount
            languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
              edges {
                size
                node { name }
              }
            }
          }
        }
        contributionsCollection {
          totalCommitContributions
          totalPullRequestContributions
          totalIssueContributions
        }
      }
    }
    """
    res = http_json(
        "https://api.github.com/graphql",
        {"query": query, "variables": {"login": USERNAME}},
    )
    if res.get("errors") and not res.get("data"):
        raise RuntimeError(str(res["errors"]))

    user = res["data"]["user"]
    repos = user["repositories"]["nodes"]
    lang_bytes: dict[str, int] = {}
    stars = 0

    for repo in repos:
        stars += int(repo.get("stargazerCount", 0))
        # Kecualikan repo profil agar skrip generator Python ini tidak mendominasi chart
        if repo.get("name", "").lower() == USERNAME.lower():
            continue
        for edge in repo.get("languages", {}).get("edges", []):
            name = edge["node"]["name"]
            lang_bytes[name] = lang_bytes.get(name, 0) + int(edge["size"])

    cc = user["contributionsCollection"]
    return {
        "stars": stars,
        "commits": int(cc["totalCommitContributions"]),
        "prs": int(cc["totalPullRequestContributions"]),
        "issues": int(cc["totalIssueContributions"]),
        "repos": int(user["repositories"]["totalCount"]),
        "followers": int(user["followers"]["totalCount"]),
        "langs": lang_bytes,
    }


def fetch_via_rest() -> dict:
    user = http_json(f"https://api.github.com/users/{USERNAME}")
    repos = http_json(
        f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner"
    )
    stars = 0
    lang_bytes: dict[str, int] = {}
    owned_count = 0

    for repo in repos:
        if repo.get("fork"):
            continue
        owned_count += 1
        stars += int(repo.get("stargazers_count", 0))
        if repo.get("name", "").lower() == USERNAME.lower():
            continue
        langs = http_json(repo["languages_url"])
        for name, size in langs.items():
            lang_bytes[name] = lang_bytes.get(name, 0) + int(size)

    return {
        "stars": stars,
        "commits": None,
        "prs": None,
        "issues": None,
        "repos": owned_count,
        "followers": int(user.get("followers", 0)),
        "langs": lang_bytes,
    }


def fmt(value: int | None) -> str:
    if value is None:
        return "-"
    if value >= 1000:
        return f"{value / 1000:.1f}k"
    return str(value)


def render_stats_svg(data: dict, updated: str) -> str:
    left_rows = [
        ("STARS", fmt(data["stars"]), "#D9B24C"),
        ("REPOS", fmt(data["repos"]), "#EFE7D6"),
        ("FOLLOWERS", fmt(data["followers"]), "#EFE7D6"),
    ]
    right_rows = [
        ("COMMITS 1Y", fmt(data["commits"]), "#E28895"),
        ("PRS", fmt(data["prs"]), "#EFE7D6"),
        ("ISSUES", fmt(data["issues"]), "#EFE7D6"),
    ]

    rows_svg = []
    for idx, y in enumerate((72, 104, 136)):
        ll, lv, lc = left_rows[idx]
        rl, rv, rc = right_rows[idx]
        rows_svg.append(
            f'<text x="28" y="{y}" class="lbl">{html.escape(ll)}</text>'
            f'<text x="202" y="{y}" text-anchor="end" class="val" fill="{lc}">{html.escape(lv)}</text>'
            f'<text x="234" y="{y}" class="lbl">{html.escape(rl)}</text>'
            f'<text x="408" y="{y}" text-anchor="end" class="val" fill="{rc}">{html.escape(rv)}</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="440" height="195" viewBox="0 0 440 195" role="img" aria-label="GitHub Stats {html.escape(USERNAME)}">
  <style>
    .hdr {{ font-family: "Courier New", "DejaVu Sans Mono", Menlo, monospace; font-size: 12px; font-weight: 700; letter-spacing: 1.4px; }}
    .lbl {{ font-family: "Courier New", "DejaVu Sans Mono", Menlo, monospace; font-size: 11px; font-weight: 700; fill: #A6947E; letter-spacing: 0.8px; }}
    .val {{ font-family: "Courier New", "DejaVu Sans Mono", Menlo, monospace; font-size: 18px; font-weight: 700; }}
    .ftr {{ font-family: "Courier New", "DejaVu Sans Mono", Menlo, monospace; font-size: 10px; fill: #A6947E; letter-spacing: 0.8px; }}
  </style>
  <g shape-rendering="crispEdges">
    <rect width="440" height="195" fill="#161412"/>
    <rect x="4" y="4" width="432" height="187" fill="#0D100F"/>
    <rect x="8" y="8" width="424" height="179" fill="none" stroke="#1F5E3B" stroke-width="2"/>
    <rect x="356" y="23" width="13" height="8" fill="#B3262A"/>
    <rect x="369" y="23" width="13" height="8" fill="#EFE7D6"/>
    <rect x="382" y="23" width="13" height="8" fill="#1F5E3B"/>
    <rect x="395" y="23" width="13" height="8" fill="#D9B24C"/>
    <rect x="28" y="41" width="384" height="2" fill="#1F5E3B"/>
    <rect x="217" y="54" width="1" height="92" fill="#1F5E3B"/>
    <rect x="28" y="156" width="384" height="1" fill="#1F5E3B"/>
  </g>
  <text x="28" y="31" class="hdr" fill="#D9B24C">// GITHUB_STATS</text>
  {"".join(rows_svg)}
  <text x="28" y="175" class="ftr">USER: {html.escape(USERNAME.upper())}</text>
  <text x="408" y="175" text-anchor="end" class="ftr">SYNCED: {html.escape(updated)}</text>
</svg>
"""


def render_top_langs_svg(data: dict, updated: str) -> str:
    sorted_langs = sorted(data["langs"].items(), key=lambda kv: kv[1], reverse=True)[:6]
    total = sum(size for _, size in sorted_langs)

    bar_x, bar_y, bar_w, bar_h = 28, 58, 384, 16
    bar_svg = [f'<rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" fill="#161412"/>']
    legend_svg = []

    if total > 0:
        cur_x = bar_x
        for i, (name, size) in enumerate(sorted_langs):
            color = PALETTE[i % len(PALETTE)]
            pct = (size / total) * 100.0
            if i == len(sorted_langs) - 1:
                seg_w = max(0, (bar_x + bar_w) - cur_x)
            else:
                seg_w = max(2, round((size / total) * bar_w))
            if seg_w > 0:
                bar_svg.append(
                    f'<rect x="{cur_x}" y="{bar_y}" width="{seg_w}" height="{bar_h}" fill="{color}"/>'
                )
            cur_x += seg_w

            col = i % 2
            row = i // 2
            lx = 28 if col == 0 else 232
            rx = 204 if col == 0 else 408
            ly = 102 + row * 22
            display_name = name if len(name) <= 13 else name[:12] + "."
            legend_svg.append(
                f'<rect x="{lx}" y="{ly - 9}" width="10" height="10" fill="{color}" shape-rendering="crispEdges"/>'
                f'<text x="{lx + 18}" y="{ly}" class="lang">{html.escape(display_name)}</text>'
                f'<text x="{rx}" y="{ly}" text-anchor="end" class="pct">{pct:.1f}%</text>'
            )
    else:
        legend_svg.append(
            '<text x="220" y="120" text-anchor="middle" class="lang">NO LANGUAGE DATA YET</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="440" height="195" viewBox="0 0 440 195" role="img" aria-label="Top Languages {html.escape(USERNAME)}">
  <style>
    .hdr {{ font-family: "Courier New", "DejaVu Sans Mono", Menlo, monospace; font-size: 12px; font-weight: 700; letter-spacing: 1.4px; }}
    .lang {{ font-family: "Courier New", "DejaVu Sans Mono", Menlo, monospace; font-size: 12px; font-weight: 700; fill: #EFE7D6; }}
    .pct {{ font-family: "Courier New", "DejaVu Sans Mono", Menlo, monospace; font-size: 12px; font-weight: 700; fill: #A6947E; }}
    .ftr {{ font-family: "Courier New", "DejaVu Sans Mono", Menlo, monospace; font-size: 10px; fill: #A6947E; letter-spacing: 0.8px; }}
  </style>
  <g shape-rendering="crispEdges">
    <rect width="440" height="195" fill="#161412"/>
    <rect x="4" y="4" width="432" height="187" fill="#0D100F"/>
    <rect x="8" y="8" width="424" height="179" fill="none" stroke="#1F5E3B" stroke-width="2"/>
    <rect x="356" y="23" width="13" height="8" fill="#B3262A"/>
    <rect x="369" y="23" width="13" height="8" fill="#EFE7D6"/>
    <rect x="382" y="23" width="13" height="8" fill="#1F5E3B"/>
    <rect x="395" y="23" width="13" height="8" fill="#D9B24C"/>
    <rect x="28" y="41" width="384" height="2" fill="#1F5E3B"/>
    {"".join(bar_svg)}
    <rect x="28" y="158" width="384" height="1" fill="#1F5E3B"/>
  </g>
  <text x="28" y="31" class="hdr" fill="#E28895">// TOP_LANGUAGES</text>
  {"".join(legend_svg)}
  <text x="28" y="175" class="ftr">TOP {len(sorted_langs)} BY BYTES (PUBLIC)</text>
  <text x="408" y="175" text-anchor="end" class="ftr">SYNCED: {html.escape(updated)}</text>
</svg>
"""


def main() -> None:
    try:
        data = fetch_via_graphql()
    except (urllib.error.URLError, KeyError, RuntimeError):
        data = fetch_via_rest()

    updated = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    os.makedirs("assets", exist_ok=True)
    with open("assets/stats.svg", "w", encoding="utf-8") as f:
        f.write(render_stats_svg(data, updated))
    with open("assets/top-langs.svg", "w", encoding="utf-8") as f:
        f.write(render_top_langs_svg(data, updated))


if __name__ == "__main__":
    main()
