"""Draws profile.svg and activity.svg from live GitHub data. Standard library only."""
import base64, json, os, urllib.request
from datetime import date, datetime, timezone
from html import escape

USER = "jeevansagale"
EMAIL = "jeevansagale9@gmail.com"   # edit these two by hand
STATUS = "Open to work"
MAIN_LANGUAGE = "C++"               # "" = detect from your repos
W = 640
BG, INK, GREEN, CLAY, LINE = "#F3EFE5", "#273C35", "#426B59", "#C77B58", "#DDD5C3"
SHADES = [LINE, "#B5C9B4", "#86A98C", "#527967", "#273C35"]

QUERY = """query($login:String!){ user(login:$login){
  name login location company createdAt avatarUrl(size:240)
  pullRequests{totalCount} issues{totalCount}
  repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST,ISSUE]){totalCount}
  contributionsCollection{ totalCommitContributions totalPullRequestContributions
    totalIssueContributions totalPullRequestReviewContributions
    contributionCalendar{ totalContributions weeks{ contributionDays{date contributionCount weekday} } } }
  repositories(first:100, ownerAffiliations:OWNER, isFork:false, privacy:PUBLIC){
    totalCount nodes{ stargazerCount languages(first:10){ edges{ size node{name} } } } } } }"""

def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": "bearer " + os.environ["GITHUB_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if "errors" in body:
        raise SystemExit(body["errors"])
    user = body["data"]["user"]
    # images inside a README SVG must be embedded, not linked
    with urllib.request.urlopen(user["avatarUrl"], timeout=30) as res:
        user["avatar"] = (f'data:{res.headers.get_content_type()};base64,'
                          + base64.b64encode(res.read()).decode())
    return user

def text(x, y, s, size=13, fill=INK, weight=400, anchor="start"):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
            f'font-weight="{weight}" text-anchor="{anchor}">{escape(str(s))}</text>')

def rect(x, y, w, h, fill, r=3):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}"/>'

def svg(height, title, parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{height}" '
            f'viewBox="0 0 {W} {height}" role="img" aria-label="{escape(title)}" '
            f'font-family="Segoe UI, Ubuntu, sans-serif">'
            f'{rect(0, 0, W, height, BG, 12)}{"".join(parts)}</svg>')

def top_language(repos):
    sizes = {}
    for repo in repos:
        for e in repo["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    return max(sizes, key=sizes.get) if sizes else "-"

def profile_card(u):
    repos = u["repositories"]
    joined = datetime.fromisoformat(u["createdAt"].replace("Z", "+00:00"))
    name = u["name"] or u["login"]
    p = ['<clipPath id="a"><circle cx="100" cy="110" r="68"/></clipPath>',
         f'<image href="{u["avatar"]}" x="32" y="42" width="136" height="136" clip-path="url(#a)"/>',
         text(196, 56, name, 28, INK, 700), text(196, 80, "@" + u["login"], 15, GREEN)]
    facts = [("Location", u["location"] or "-"), ("Organization", u["company"] or "-"),
             ("Joined", joined.strftime("%b %Y")), ("Main language", MAIN_LANGUAGE or top_language(repos["nodes"])),
             ("Public repos", repos["totalCount"]), ("Email", EMAIL), ("Status", STATUS)]
    for i, (label, value) in enumerate(facts):
        y = 112 + i * 22
        p += [text(196, y, label, 13, GREEN), text(312, y, value, 13, INK, 600)]
    p.append(text(100, 214, f"Updated {datetime.now(timezone.utc):%d %b %Y}", 11, GREEN, anchor="middle"))
    return svg(268, f"{name}'s GitHub profile", p)

def activity_card(u):
    c = u["contributionsCollection"]
    cal = c["contributionCalendar"]
    repos = u["repositories"]["nodes"]
    p = []
    stats = [("Stars", sum(r["stargazerCount"] for r in repos)),
             ("Commits (1 yr)", c["totalCommitContributions"]),
             ("Pull requests", u["pullRequests"]["totalCount"]),
             ("Issues", u["issues"]["totalCount"]),
             ("Contributed to", u["repositoriesContributedTo"]["totalCount"])]
    for i, (label, value) in enumerate(stats):
        x = 64 + i * 128
        p += [text(x, 46, value, 26, INK, 700, "middle"), text(x, 66, label, 12, GREEN, anchor="middle")]

    days = [d for w in cal["weeks"] for d in w["contributionDays"]]
    last = days[-31:]
    peak = max([d["contributionCount"] for d in last] + [1])
    p += [text(29, 108, "Last 31 days", 14, INK, 700), text(611, 108, f"peak {peak} a day", 12, GREEN, anchor="end")]
    for i, d in enumerate(last):
        n = d["contributionCount"]
        h = max(2, n / peak * 70)
        p.append(rect(29 + i * 18.8, 192 - h, 14, h, CLAY if n == peak else GREEN if n else LINE, 2))
    for i in (0, len(last) - 1):
        when = date.fromisoformat(last[i]["date"]).strftime("%d %b")
        p.append(text(29 if i == 0 else 611, 208, when, 11, GREEN, anchor="start" if i == 0 else "end"))

    p.append(text(29, 244, f'{cal["totalContributions"]} contributions in the last year', 14, INK, 700))
    busiest = max([d["contributionCount"] for d in days] + [1])
    month, label_x = None, -100
    for col, week in enumerate(cal["weeks"]):
        x = 29 + col * 11
        first = date.fromisoformat(week["contributionDays"][0]["date"])
        if first.month != month:
            month = first.month
            if x - label_x >= 30 and x < 590:
                p.append(text(x, 264, first.strftime("%b"), 10, GREEN))
                label_x = x
        for d in week["contributionDays"]:
            n = d["contributionCount"]
            level = 0 if n == 0 else min(4, 1 + int(3 * (n / busiest) ** 0.5))
            p.append(rect(x, 272 + d["weekday"] * 11, 9, 9, SHADES[level], 2))

    mix = [("Commits", c["totalCommitContributions"]), ("Pull requests", c["totalPullRequestContributions"]),
           ("Issues", c["totalIssueContributions"]), ("Reviews", c["totalPullRequestReviewContributions"])]
    total = sum(n for _, n in mix) or 1
    p.append(text(29, 384, "Activity mix (1 yr)", 14, INK, 700))
    for i, (label, n) in enumerate(mix):
        y = 410 + i * 22
        p += [text(29, y, label, 12), rect(140, y - 9, 410, 8, LINE, 4),
              rect(140, y - 9, max(4, n / total * 410), 8, GREEN, 4),
              text(611, y, n, 12, INK, 600, "end")]
    return svg(500, f'{u["login"]}\'s GitHub activity', p)

if __name__ == "__main__":
    user = fetch()
    for filename, draw in (("profile.svg", profile_card), ("activity.svg", activity_card)):
        with open(filename, "w", encoding="utf-8") as f:
            f.write(draw(user))
