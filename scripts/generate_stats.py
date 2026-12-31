#!/usr/bin/env python3
"""
Generate Neo-Brutalism GitHub Stats & Top Languages SVG cards directly via GitHub API.
Zero external dependencies (Python 3 stdlib only), zero Vercel rate-limit breakage.
"""
import html
import json
import os
import urllib.request

USERNAME = os.environ.get("GITHUB_USERNAME", "kanxey")
TOKEN = os.environ.get("GITHUB_TOKEN", "")

LANG_COLORS = {
    "PHP": "#777BB4",
    "JavaScript": "#FACC15",
    "CSS": "#38BDF8",
    "HTML": "#FF4D2E",
    "Python": "#4ADE80",
    "TypeScript": "#3B82F6",
    "Shell": "#7CE8A8",
    "SCSS": "#F472B6",
    "Vue": "#42B883",
}


def gh_get(url):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "kanxey-profile-stats",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_profile_data(username):
    user = gh_get(f"https://api.github.com/users/{username}")
    repos = []
    page = 1
    while page <= 5:
        batch = gh_get(
            f"https://api.github.com/users/{username}/repos?per_page=100&type=owner&page={page}"
        )
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    total_stars = sum(int(r.get("stargazers_count", 0)) for r in repos)
    total_forks = sum(int(r.get("forks_count", 0)) for r in repos)
    own_repos = [r for r in repos if not r.get("fork")]

    lang_bytes = {}
    for repo in own_repos:
        lang_url = repo.get("languages_url")
        if not lang_url:
            continue
        try:
            langs = gh_get(lang_url)
            for k, v in langs.items():
                lang_bytes[k] = lang_bytes.get(k, 0) + int(v)
        except Exception:
            primary = repo.get("language")
            if primary:
                lang_bytes[primary] = lang_bytes.get(primary, 0) + 1

    return {
        "public_repos": int(user.get("public_repos", len(repos))),
        "followers": int(user.get("followers", 0)),
        "total_stars": total_stars,
        "total_forks": total_forks,
        "lang_bytes": lang_bytes,
    }


def render_stats_svg(data, username):
    repos = data["public_repos"]
    stars = data["total_stars"]
    forks = data["total_forks"]
    followers = data["followers"]
    esc_user = html.escape(username)

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="460" height="210" viewBox="0 0 460 210" role="img" aria-label="{esc_user} GitHub Stats">
  <defs>
    <clipPath id="sClip">
      <rect x="6" y="6" width="442" height="192" rx="12" ry="12" />
    </clipPath>
  </defs>

  <!-- Hard Neo-Brutalism Shadow -->
  <rect x="12" y="12" width="442" height="192" rx="12" ry="12" fill="#181818" />

  <g clip-path="url(#sClip)">
    <rect x="6" y="6" width="442" height="192" fill="#FAF6EB" />
    <rect x="6" y="6" width="442" height="40" fill="#FFE14D" />
    <line x1="6" y1="46" x2="448" y2="46" stroke="#181818" stroke-width="2.5" />
  </g>

  <rect x="6" y="6" width="442" height="192" rx="12" ry="12" fill="none" stroke="#181818" stroke-width="3" />

  <!-- Header -->
  <circle cx="26" cy="26" r="5.5" fill="#FF4D2E" stroke="#181818" stroke-width="2" />
  <text x="42" y="31" font-family="system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="14.5" font-weight="900" fill="#181818">KanxeY GitHub Stats</text>
  <rect x="352" y="15" width="82" height="22" rx="6" fill="#FFFFFF" stroke="#181818" stroke-width="1.8" />
  <text x="393" y="30" text-anchor="middle" font-family="ui-monospace, SFMono-Regular, Menlo, monospace" font-size="10.5" font-weight="800" fill="#181818">@{esc_user}</text>

  <!-- 2x2 Stat Tiles -->
  <!-- Tile 1: Public Repos -->
  <rect x="25" y="63" width="196" height="54" rx="8" fill="#181818" />
  <rect x="22" y="60" width="196" height="54" rx="8" fill="#FFFFFF" stroke="#181818" stroke-width="2.2" />
  <rect x="32" y="72" width="30" height="30" rx="6" fill="#7DD3FC" stroke="#181818" stroke-width="1.8" />
  <text x="47" y="92" text-anchor="middle" font-family="system-ui, sans-serif" font-size="14" font-weight="900" fill="#181818">R</text>
  <text x="72" y="81" font-family="system-ui, sans-serif" font-size="11.5" font-weight="700" fill="#4A5568">Public Repos</text>
  <text x="72" y="103" font-family="system-ui, sans-serif" font-size="20" font-weight="900" fill="#181818">{repos}</text>

  <!-- Tile 2: Total Stars -->
  <rect x="239" y="63" width="196" height="54" rx="8" fill="#181818" />
  <rect x="236" y="60" width="196" height="54" rx="8" fill="#FFFFFF" stroke="#181818" stroke-width="2.2" />
  <rect x="246" y="72" width="30" height="30" rx="6" fill="#FFE14D" stroke="#181818" stroke-width="1.8" />
  <text x="261" y="93" text-anchor="middle" font-family="system-ui, sans-serif" font-size="15" font-weight="900" fill="#181818">&#9733;</text>
  <text x="286" y="81" font-family="system-ui, sans-serif" font-size="11.5" font-weight="700" fill="#4A5568">Stars Earned</text>
  <text x="286" y="103" font-family="system-ui, sans-serif" font-size="20" font-weight="900" fill="#181818">{stars}</text>

  <!-- Tile 3: Total Forks -->
  <rect x="25" y="131" width="196" height="54" rx="8" fill="#181818" />
  <rect x="22" y="128" width="196" height="54" rx="8" fill="#FFFFFF" stroke="#181818" stroke-width="2.2" />
  <rect x="32" y="140" width="30" height="30" rx="6" fill="#7CE8A8" stroke="#181818" stroke-width="1.8" />
  <text x="47" y="160" text-anchor="middle" font-family="system-ui, sans-serif" font-size="14" font-weight="900" fill="#181818">F</text>
  <text x="72" y="149" font-family="system-ui, sans-serif" font-size="11.5" font-weight="700" fill="#4A5568">Total Forks</text>
  <text x="72" y="171" font-family="system-ui, sans-serif" font-size="20" font-weight="900" fill="#181818">{forks}</text>

  <!-- Tile 4: Followers -->
  <rect x="239" y="131" width="196" height="54" rx="8" fill="#181818" />
  <rect x="236" y="128" width="196" height="54" rx="8" fill="#FFFFFF" stroke="#181818" stroke-width="2.2" />
  <rect x="246" y="140" width="30" height="30" rx="6" fill="#FF4D2E" stroke="#181818" stroke-width="1.8" />
  <text x="261" y="160" text-anchor="middle" font-family="system-ui, sans-serif" font-size="14" font-weight="900" fill="#FFFFFF">@</text>
  <text x="286" y="149" font-family="system-ui, sans-serif" font-size="11.5" font-weight="700" fill="#4A5568">Followers</text>
  <text x="286" y="171" font-family="system-ui, sans-serif" font-size="20" font-weight="900" fill="#181818">{followers}</text>
</svg>
"""


def render_langs_svg(lang_bytes):
    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:5]
    total = sum(v for _, v in sorted_langs) or 1

    fallback_palette = ["#FF4D2E", "#FFE14D", "#7DD3FC", "#7CE8A8", "#DDD6FE"]
    items = []
    for idx, (name, count) in enumerate(sorted_langs):
        pct = (count / total) * 100.0
        color = LANG_COLORS.get(name, fallback_palette[idx % len(fallback_palette)])
        items.append((name, pct, color))

    bar_x = 24
    bar_w = 398
    seg_svg = []
    cur_x = float(bar_x)
    for idx, (name, pct, color) in enumerate(items):
        w = (bar_w - (cur_x - bar_x)) if idx == len(items) - 1 else (bar_w * (pct / 100.0))
        seg_svg.append(
            f'<rect x="{cur_x:.1f}" y="62" width="{max(0.0, w):.1f}" height="16" fill="{color}" />'
        )
        cur_x += w

    legend_svg = []
    for idx, (name, pct, color) in enumerate(items):
        col = idx % 2
        row = idx // 2
        lx = 24 + col * 204
        ly = 108 + row * 31
        legend_svg.append(
            f'<rect x="{lx}" y="{ly - 11}" width="13" height="13" rx="3" fill="{color}" stroke="#181818" stroke-width="1.8" />'
            f'<text x="{lx + 20}" y="{ly}" font-family="system-ui, -apple-system, sans-serif" font-size="13" font-weight="800" fill="#181818">{html.escape(name)}</text>'
            f'<text x="{lx + 188}" y="{ly}" text-anchor="end" font-family="ui-monospace, Menlo, monospace" font-size="12" font-weight="700" fill="#364752">{pct:.1f}%</text>'
        )

    if not items:
        legend_svg.append(
            '<text x="24" y="116" font-family="system-ui, sans-serif" font-size="13" font-weight="700" fill="#4A5568">No public language data yet.</text>'
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="446" height="210" viewBox="0 0 446 210" role="img" aria-label="KanxeY Top Languages">
  <defs>
    <clipPath id="lClip">
      <rect x="6" y="6" width="428" height="192" rx="12" ry="12" />
    </clipPath>
    <clipPath id="barClip">
      <rect x="24" y="62" width="398" height="16" rx="8" ry="8" />
    </clipPath>
  </defs>

  <!-- Hard Neo-Brutalism Shadow -->
  <rect x="12" y="12" width="428" height="192" rx="12" ry="12" fill="#181818" />

  <g clip-path="url(#lClip)">
    <rect x="6" y="6" width="428" height="192" fill="#FFF8DC" />
    <rect x="6" y="6" width="428" height="40" fill="#7CE8A8" />
    <line x1="6" y1="46" x2="434" y2="46" stroke="#181818" stroke-width="2.5" />
  </g>

  <rect x="6" y="6" width="428" height="192" rx="12" ry="12" fill="none" stroke="#181818" stroke-width="3" />

  <!-- Header -->
  <circle cx="26" cy="26" r="5.5" fill="#181818" />
  <text x="40" y="31" font-family="system-ui, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="14.5" font-weight="900" fill="#181818">Most Used Languages</text>

  <!-- Progress Bar -->
  <g clip-path="url(#barClip)">
    <rect x="24" y="62" width="398" height="16" fill="#E6E4D5" />
    {"".join(seg_svg)}
  </g>
  <rect x="24" y="62" width="398" height="16" rx="8" ry="8" fill="none" stroke="#181818" stroke-width="2" />

  <!-- Legend -->
  {"".join(legend_svg)}
</svg>
"""


def main():
    data = fetch_profile_data(USERNAME)
    with open("stats-card.svg", "w", encoding="utf-8") as f:
        f.write(render_stats_svg(data, USERNAME))
    with open("langs-card.svg", "w", encoding="utf-8") as f:
        f.write(render_langs_svg(data["lang_bytes"]))
    print("Generated stats-card.svg and langs-card.svg successfully.")


if __name__ == "__main__":
    main()
