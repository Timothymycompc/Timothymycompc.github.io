"""Refreshes the live GitHub-derived parts of the portfolio (index.html), nothing else.

1. Numbers wrapped in a marker like <span data-auto="fixed">9</span>:
   - fixed: distinct other-people's repos where a bug I reported was closed as completed (fixed)
2. The badge row between <!-- badges:start --> and <!-- badges:end -->, pulled from my GitHub profile README
   (Timothymycompc/timothymycompc), which owns the badges and keeps their numbers current. The site only asks for
   that one block and draws it as HTML, so the two pages always show the same badges in the same order.
   If the profile can't be read, the row is left as it is.

Everything else on the page (prose, project facts, hours) is left exactly as written.
Runs in GitHub Actions with the built-in GITHUB_TOKEN. Stdlib only.
"""
import html, json, os, re, sys, urllib.parse, urllib.request

ME = "Timothymycompc"
TOKEN = os.environ.get("GITHUB_TOKEN", "")
PROFILE_README = f"https://raw.githubusercontent.com/{ME}/{ME.lower()}/main/README.md"
BADGES = re.compile(r"<!-- badges:start -->(.*?)<!-- badges:end -->", re.S)


def search(q):
    url = "https://api.github.com/search/issues?" + urllib.parse.urlencode({"q": q, "per_page": 100})
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "portfolio-stats",
                                               **({"Authorization": f"Bearer {TOKEN}"} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def repo_of(i):
    return i["repository_url"].split("/repos/", 1)[1]


def badges_html(md):
    """The profile's markdown badge block as HTML: [![alt](img)](link) and ![alt](img), in order. None if no block."""
    m = BADGES.search(md)
    if not m:
        return None
    out = []
    for b in re.finditer(r"\[!\[([^\]]*)\]\(([^)\s]+)\)\]\(([^)\s]+)\)|!\[([^\]]*)\]\(([^)\s]+)\)", m.group(1)):
        if b.group(1) is not None:
            alt, src, href = b.group(1), b.group(2), b.group(3)
            out.append(f'<a href="{html.escape(href)}"><img src="{html.escape(src)}" alt="{html.escape(alt)}" loading="lazy"></a>')
        else:
            out.append(f'<img src="{html.escape(b.group(5))}" alt="{html.escape(b.group(4))}" loading="lazy">')
    return "\n    ".join(out) if out else None


def profile_badges():
    try:
        req = urllib.request.Request(PROFILE_README, headers={"User-Agent": "portfolio-stats"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return badges_html(r.read().decode("utf-8"))
    except Exception as e:
        print(f"profile badges not read ({e}); badge row left as is")
        return None


def apply(s, values, badges):
    for key, val in values.items():
        s = re.sub(rf'(data-auto="{key}">)\d+(<)', rf'\g<1>{val}\g<2>', s)
    if badges:
        s = BADGES.sub(lambda _: f"<!-- badges:start -->\n    {badges}\n    <!-- badges:end -->", s)
    return s


if __name__ == "__main__":
    # Offline: python3 update_portfolio.py --badges-from <profile README.md>  (redraws only the badge row)
    if len(sys.argv) == 3 and sys.argv[1] == "--badges-from":
        values, badges = {}, badges_html(open(sys.argv[2]).read())
    else:
        fixed = search(f'author:{ME} type:issue -user:{ME} is:closed reason:completed "version 1"')
        values, badges = {"fixed": str(len({repo_of(i) for i in fixed["items"]}))}, profile_badges()
    p = "index.html"
    s = open(p).read()
    open(p, "w").write(apply(s, values, badges))
    print({**values, "badges": "updated" if badges else "unchanged"})
