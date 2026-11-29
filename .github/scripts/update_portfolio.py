"""Refreshes the live GitHub-derived parts of the portfolio (index.html), nothing else.

1. Numbers wrapped in a marker like <span data-auto="fixed">9</span>:
   - fixed: other teams' projects that fixed a bug I reported, read from the profile's "upstream fixes" badge
2. The badge row between <!-- badges:start --> and <!-- badges:end -->, pulled from my GitHub profile README
   (Timothymycompc/timothymycompc), which owns the badges and keeps their numbers current. The site only asks for
   that one block and draws it as HTML, so the two pages always show the same badges in the same order.
   If the profile can't be read, the row is left as it is.

Everything else on the page (prose, project facts, hours) is left exactly as written.
Runs in GitHub Actions. Stdlib only.
"""
import html, re, sys, urllib.request

ME = "Timothymycompc"
PROFILE_README = f"https://raw.githubusercontent.com/{ME}/{ME.lower()}/main/README.md"
BADGES = re.compile(r"<!-- badges:start -->(.*?)<!-- badges:end -->", re.S)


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


def fixed_count(md):
    m = re.search(r"upstream_fixes_from_my_reports-(\d+)_projects", md)
    return {"fixed": m.group(1)} if m else {}


def profile():
    """(numbers, badge row) from the profile README; nothing if it can't be read, so the page is left as is."""
    try:
        req = urllib.request.Request(PROFILE_README, headers={"User-Agent": "portfolio-stats"})
        with urllib.request.urlopen(req, timeout=30) as r:
            md = r.read().decode("utf-8")
        return fixed_count(md), badges_html(md)
    except Exception as e:
        print(f"profile not read ({e}); page left as is")
        return {}, None


def apply(s, values, badges):
    for key, val in values.items():
        s = re.sub(rf'(data-auto="{key}">)\d+(<)', rf'\g<1>{val}\g<2>', s)
    if badges:
        s = BADGES.sub(lambda _: f"<!-- badges:start -->\n    {badges}\n    <!-- badges:end -->", s)
    return s


if __name__ == "__main__":
    # Offline: python3 update_portfolio.py --from <profile README.md>
    if len(sys.argv) == 3 and sys.argv[1] == "--from":
        md = open(sys.argv[2]).read()
        values, badges = fixed_count(md), badges_html(md)
    else:
        values, badges = profile()
    p = "index.html"
    s = open(p).read()
    open(p, "w").write(apply(s, values, badges))
    print({**values, "badges": "updated" if badges else "unchanged"})
