#!/usr/bin/env python3
"""
Generate Neo-Brutalism GitHub Stats (Public Repos, Current Streak, Total Contributions, Longest Streak)
& Most Used Languages SVG cards via official GitHub REST + GraphQL APIs (with public calendar fallback).
Zero external dependencies (Python 3 stdlib only).
"""
import html
import json
import os
import re
import urllib.request
from datetime import date, datetime, timedelta, timezone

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


def gh_graphql(query, variables):
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    headers = {
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "kanxey-profile-stats",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        if res.get("errors"):
            raise RuntimeError(f"GraphQL error: {res['errors']}")
        return res.get("data", {})


def compute_contribution_metrics(day_counts, today=None):
    """Compute (total_contributions, current_streak, longest_streak) from {YYYY-MM-DD: count}."""
    if not day_counts:
        return 0, 0, 0

    if today is None:
        today = datetime.now(timezone.utc).date()

    parsed = {}
    for d_str, cnt in day_counts.items():
        try:
            d_obj = date.fromisoformat(d_str)
            parsed[d_obj] = max(parsed.get(d_obj, 0), int(cnt))
        except Exception:
            continue

    if not parsed:
        return 0, 0, 0

    # Allow +1 day for eastern timezones ahead of UTC
    max_allowed = today + timedelta(days=1)
    valid_days = {d: c for d, c in parsed.items() if d <= max_allowed}
    total_contributions = sum(valid_days.values())

    # Longest streak across all chronological calendar days
    first_day = min(valid_days.keys())
    last_day = max(max(valid_days.keys()), today)
    longest_streak = 0
    run = 0
    cur = first_day
    while cur <= last_day:
        if valid_days.get(cur, 0) > 0:
            run += 1
            if run > longest_streak:
                longest_streak = run
        else:
            run = 0
        cur += timedelta(days=1)

    # Current streak: start from tomorrow (if tz ahead & active), else today, else yesterday
    tomorrow = today + timedelta(days=1)
    yesterday = today - timedelta(days=1)
    if valid_days.get(tomorrow, 0) > 0:
        anchor = tomorrow
    elif valid_days.get(today, 0) > 0:
        anchor = today
    elif valid_days.get(yesterday, 0) > 0:
        anchor = yesterday
    else:
        anchor = None

    current_streak = 0
    if anchor is not None:
        d = anchor
        while valid_days.get(d, 0) > 0:
            current_streak += 1
            d -= timedelta(days=1)

    return total_contributions, current_streak, longest_streak


def fetch_contributions_graphql(username):
    years_query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionYears
        }
      }
    }
    """
    data = gh_graphql(years_query, {"login": username})
    years = (
        data.get("user", {})
        .get("contributionsCollection", {})
        .get("contributionYears", [])
    )
    if not years:
        years = [datetime.now(timezone.utc).year]

    cal_query = """
    query($login: String!, $from: DateTime!, $to: DateTime!) {
      user(login: $login) {
        contributionsCollection(from: $from, to: $to) {
          contributionCalendar {
            weeks {
              contributionDays {
                date
                contributionCount
              }
            }
          }
        }
      }
    }
    """
    day_counts = {}
    for yr in sorted(set(int(y) for y in years)):
        yr_data = gh_graphql(
            cal_query,
            {
                "login": username,
                "from": f"{yr}-01-01T00:00:00Z",
                "to": f"{yr}-12-31T23:59:59Z",
            },
        )
        weeks = (
            yr_data.get("user", {})
            .get("contributionsCollection", {})
            .get("contributionCalendar", {})
            .get("weeks", [])
        )
        for wk in weeks:
            for day in wk.get("contributionDays", []):
                d_str = day.get("date")
                cnt = int(day.get("contributionCount", 0))
                if d_str:
                    day_counts[d_str] = max(day_counts.get(d_str, 0), cnt)

    return compute_contribution_metrics(day_counts)


def parse_contributions_html(markup):
    """Fallback parser for GitHub's public /users/<user>/contributions HTML fragment."""
    id_to_date = {}
    for m in re.finditer(r'<td\b([^>]+)>', markup):
        attrs = m.group(1)
        d_m = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', attrs)
        id_m = re.search(r'\bid="([^"]+)"', attrs)
        if d_m and id_m:
            id_to_date[id_m.group(1)] = d_m.group(1)

    day_counts = {d: 0 for d in id_to_date.values()}
    for m in re.finditer(r'<tool-tip\b[^>]*for="([^"]+)"[^>]*>(.*?)</tool-tip>', markup, re.S):
        cid, text = m.group(1), m.group(2).strip()
        if cid not in id_to_date:
            continue
        num_m = re.search(r'(\d+)\s+contribution', text)
        cnt = int(num_m.group(1)) if num_m else 0
        d_str = id_to_date[cid]
        day_counts[d_str] = max(day_counts.get(d_str, 0), cnt)
    return day_counts


def fetch_contributions_public_html(username, created_year):
    cur_year = datetime.now(timezone.utc).year
    start_year = max(2008, min(created_year, cur_year))
    day_counts = {}
    for yr in range(start_year, cur_year + 1):
        url = f"https://github.com/users/{username}/contributions?from={yr}-01-01&to={yr}-12-31"
        req = urllib.request.Request(url, headers={"User-Agent": "kanxey-profile-stats"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            markup = resp.read().decode("utf-8", errors="replace")
        for d_str, cnt in parse_contributions_html(markup).items():
            day_counts[d_str] = max(day_counts.get(d_str, 0), cnt)
    return compute_contribution_metrics(day_counts)


def fetch_profile_data(username):
    user = gh_get(f"https://api.github.com/users/{username}")
    created_at = str(user.get("created_at", ""))
    created_year = int(created_at[:4]) if len(created_at) >= 4 and created_at[:4].isdigit() else datetime.now(timezone.utc).year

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

    total_contribs, current_streak, longest_streak = 0, 0, 0
    fetched = False
    if TOKEN:
        try:
            total_contribs, current_streak, longest_streak = fetch_contributions_graphql(username)
            fetched = True
        except Exception as exc:
            print("GraphQL fetch failed, trying public calendar fallback:", exc)

    if not fetched:
        try:
            total_contribs, current_streak, longest_streak = fetch_contributions_public_html(username, created_year)
        except Exception as exc:
            print("Warning: public calendar fallback failed:", exc)

    return {
        "public_repos": int(user.get("public_repos", len(repos))),
        "current_streak": current_streak,
        "total_contributions": total_contribs,
        "longest_streak": longest_streak,
        "lang_bytes": lang_bytes,
    }


def render_stats_svg(data, username):
    repos = int(data.get("public_repos", 0))
    cur_streak = int(data.get("current_streak", 0))
    total_contribs = int(data.get("total_contributions", 0))
    longest_streak = int(data.get("longest_streak", 0))
    esc_user = html.escape(username)

    cur_unit = "day" if cur_streak == 1 else "days"
    long_unit = "day" if longest_streak == 1 else "days"

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="460" height="210" viewBox="0 0 460 210" role="img" aria-label="{esc_user} GitHub Contribution Stats">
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
  <path d="M41 79h12v14h-12zM44 83h6M44 87h4" fill="none" stroke="#181818" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
  <text x="72" y="81" font-family="system-ui, sans-serif" font-size="11.5" font-weight="700" fill="#4A5568">Public Repos</text>
  <text x="72" y="103" font-family="system-ui, sans-serif" font-size="20" font-weight="900" fill="#181818">{repos:,}</text>

  <!-- Tile 2: Current Streak -->
  <rect x="239" y="63" width="196" height="54" rx="8" fill="#181818" />
  <rect x="236" y="60" width="196" height="54" rx="8" fill="#FFFFFF" stroke="#181818" stroke-width="2.2" />
  <rect x="246" y="72" width="30" height="30" rx="6" fill="#FFE14D" stroke="#181818" stroke-width="1.8" />
  <path d="M261 78c1.5 3 5 5.2 5 9.2a5 5 0 0 1-10 0c0-2 1-4 2.5-5.5 0 1.5.8 2.3 1.5 2.5-.3-2.2.2-4.4 1-6.2z" fill="#FF4D2E" stroke="#181818" stroke-width="1.6" stroke-linejoin="round" />
  <text x="286" y="81" font-family="system-ui, sans-serif" font-size="11.5" font-weight="700" fill="#4A5568">Current Streak</text>
  <text x="286" y="103" font-family="system-ui, sans-serif" font-size="20" font-weight="900" fill="#181818">{cur_streak:,} <tspan font-size="12" font-weight="700" fill="#4A5568">{cur_unit}</tspan></text>

  <!-- Tile 3: Total Contributions -->
  <rect x="25" y="131" width="196" height="54" rx="8" fill="#181818" />
  <rect x="22" y="128" width="196" height="54" rx="8" fill="#FFFFFF" stroke="#181818" stroke-width="2.2" />
  <rect x="32" y="140" width="30" height="30" rx="6" fill="#7CE8A8" stroke="#181818" stroke-width="1.8" />
  <path d="M39 159v-5m5 5v-9m5 9v-12m5 12v-7" fill="none" stroke="#181818" stroke-width="2.3" stroke-linecap="round" />
  <text x="72" y="149" font-family="system-ui, sans-serif" font-size="11.2" font-weight="700" fill="#4A5568">Total Contributions</text>
  <text x="72" y="171" font-family="system-ui, sans-serif" font-size="20" font-weight="900" fill="#181818">{total_contribs:,}</text>

  <!-- Tile 4: Longest Streak -->
  <rect x="239" y="131" width="196" height="54" rx="8" fill="#181818" />
  <rect x="236" y="128" width="196" height="54" rx="8" fill="#FFFFFF" stroke="#181818" stroke-width="2.2" />
  <rect x="246" y="140" width="30" height="30" rx="6" fill="#FF4D2E" stroke="#181818" stroke-width="1.8" />
  <path d="M256 147h10v4a5 5 0 0 1-10 0v-4zm5 9v4m-3.5 0h7" fill="none" stroke="#FFFFFF" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" />
  <text x="286" y="149" font-family="system-ui, sans-serif" font-size="11.5" font-weight="700" fill="#4A5568">Longest Streak</text>
  <text x="286" y="171" font-family="system-ui, sans-serif" font-size="20" font-weight="900" fill="#181818">{longest_streak:,} <tspan font-size="12" font-weight="700" fill="#4A5568">{long_unit}</tspan></text>
</svg>
"""


def render_langs_svg(lang_bytes):
    sorted_all = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    grand_total = sum(v for _, v in sorted_all) or 1
    filtered = [(k, v) for k, v in sorted_all if (v / grand_total) * 100.0 >= 0.1][:6]
    if not filtered:
        filtered = sorted_all[:5]
    total = sum(v for _, v in filtered) or 1

    fallback_palette = ["#FF4D2E", "#FFE14D", "#7DD3FC", "#7CE8A8", "#DDD6FE", "#FBCFE8"]
    items = []
    for idx, (name, count) in enumerate(filtered):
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
    print(
        "Generated stats-card.svg and langs-card.svg:",
        {k: v for k, v in data.items() if k != "lang_bytes"},
    )


if __name__ == "__main__":
    main()
