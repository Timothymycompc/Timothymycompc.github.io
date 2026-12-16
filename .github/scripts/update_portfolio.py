"""Refreshes the parts of the portfolio (index.html) that come from my GitHub profile repo, nothing else.

The profile repo (Timothymycompc/timothymycompc) owns the shared facts; this site only asks it for them (a pull):
- README.md: the badge row between <!-- badges:start --> and <!-- badges:end -->, and the fixes count
  (its "upstream fixes" badge), shown here in <span data-auto="fixed">.
- portfolio.json: the one list of projects, statuses and hours, drawn here as
  <!-- projects:start/end --> (the Projects table rows), <!-- legend:start/end --> (what each status means),
  <!-- hours:start/end --> (the hours table rows) and <span data-auto="hours"> (the total).
So the profile and this site always show the same badges, projects, statuses and hours.
If the profile can't be read, the page is left as it is. Everything else (prose) is left exactly as written.
Runs in GitHub Actions. Stdlib only. Offline: python3 update_portfolio.py --from <profile README.md> <portfolio.json>
"""
import html, json, re, sys, urllib.request

RAW = "https://raw.githubusercontent.com/Timothymycompc/timothymycompc/main/"
BADGES = re.compile(r"<!-- badges:start -->(.*?)<!-- badges:end -->", re.S)
STATUS = {  # status -> (css class, label); the meaning of each comes from portfolio.json
    "live": ("live", "live"), "local": ("local", "on my phone"), "research": ("res", "research"),
    "built": ("built", "built"), "retired": ("off", "retired"),
}
e = html.escape


def badges_html(md):
    """The profile's markdown badge block as HTML: [![alt](img)](link) and ![alt](img), in order. None if no block."""
    m = BADGES.search(md)
    if not m:
        return None
    out = []
    for b in re.finditer(r"\[!\[([^\]]*)\]\(([^)\s]+)\)\]\(([^)\s]+)\)|!\[([^\]]*)\]\(([^)\s]+)\)", m.group(1)):
        if b.group(1) is not None:
            out.append(f'<a href="{e(b.group(3))}"><img src="{e(b.group(2))}" alt="{e(b.group(1))}" loading="lazy"></a>')
        else:
            out.append(f'<img src="{e(b.group(5))}" alt="{e(b.group(4))}" loading="lazy">')
    return "\n    ".join(out) if out else None


def fixed_count(md):
    m = re.search(r"upstream_fixes_from_my_reports-(\d+)_projects", md)
    return m.group(1) if m else None


def status_html(s):
    cls, label = STATUS[s]
    return f'<span class="st {cls}">' + ("<i></i>" if s == "live" else "") + f"{label}</span>"


def projects_html(data):
    rows = []
    for p in data["projects"]:
        tag = f"<small>{e(p['tag'])}</small>" if p.get("tag") else ""
        links = "".join(f'<a href="{e(l["url"])}">{e(l["label"])}</a>' if l.get("url") else f'<span style="opacity:.6">{e(l["label"])}</span>'
                        for l in p["links"]) or '<span style="opacity:.6">no public link</span>'
        rows.append(f'<tr><td class="name">{e(p["name"])}{tag}</td><td>{e(p["about"])} {e(p["proof"])}</td>'
                    f'<td>{status_html(p["status"])}</td><td class="lk">{links}</td></tr>')
    return "\n        ".join(rows)


def legend_html(data):
    return " · ".join(f"{status_html(k)} {e(v)}" for k, v in data["statuses"].items())


def hours_html(data):
    h = data["hours"]
    rows = [f'<tr><td>{e(n)}<div class="bar"><i data-w="{v}"></i></div></td><td class="h">~{v} h</td></tr>' for n, v in h["rows"]]
    rows.append(f'<tr class="total"><td>Aug 30 – {e(h["rows_through"])}</td><td class="h">≈ {h["rows_total"]} h</td></tr>')
    rows.append(f'<tr><td>{e(h["since"]["label"])}<div class="bar"><i data-w="{h["since"]["hours"]}"></i></div></td><td class="h">≈ {h["since"]["hours"]} h</td></tr>')
    rows.append(f'<tr class="total"><td>Total</td><td class="h">≈ {h["total"]} h</td></tr>')
    return "\n        ".join(rows)


def put(s, key, body):
    return re.sub(rf"<!-- {key}:start -->.*?<!-- {key}:end -->", lambda _: f"<!-- {key}:start -->\n        {body}\n        <!-- {key}:end -->", s, flags=re.S)


def apply(s, md, data):
    if md:
        badges, fixed = badges_html(md), fixed_count(md)
        if badges:
            s = BADGES.sub(lambda _: f"<!-- badges:start -->\n    {badges}\n    <!-- badges:end -->", s)
        if fixed:
            s = re.sub(r'(data-auto="fixed">)\d+(<)', rf"\g<1>{fixed}\g<2>", s)
    if data:
        s = put(s, "projects", projects_html(data))
        s = put(s, "legend", legend_html(data))
        s = put(s, "hours", hours_html(data))
        s = re.sub(r'(data-auto="hours">)\d+(<)', rf"\g<1>{data['hours']['total']}\g<2>", s)
        s = re.sub(r"~\d+ hours since Aug 2026", f"~{data['hours']['total']} hours since Aug 2026", s)
    return s


GATEWAY_JSON = "https://raw.githubusercontent.com/Timothymycompc/solana-pulse-ai-agent-gateway/main/gateway.json"


def follow_gateway(s, gw):
    """Every old Pulse address (gateway.json 'previous') becomes the current address of the service it belonged to.
    Entries are {"url": old, "now": "solana" | "base"} (a plain string means a Solana address)."""
    for old in (gw or {}).get("previous", []):
        url, now = (old, "solana") if isinstance(old, str) else (old.get("url"), old.get("now", "solana"))
        if url and gw.get(now) and url != gw[now]:
            s = s.replace(url, gw[now])
    return s


def fetch_gateway():
    try:
        req = urllib.request.Request(GATEWAY_JSON, headers={"User-Agent": "portfolio-stats"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception as ex:
        print(f"gateway.json not read ({ex}); addresses left as they are")
        return None


def fetch(name):
    try:
        req = urllib.request.Request(RAW + name, headers={"User-Agent": "portfolio-stats"})
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.read().decode("utf-8")
    except Exception as ex:
        print(f"{name} not read from the profile ({ex}); its parts left as they are")
        return None


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--from":
        md, raw = open(sys.argv[2]).read(), open(sys.argv[3]).read()
    else:
        md, raw = fetch("README.md"), fetch("portfolio.json")
    data = json.loads(raw) if raw else None
    if data and any(p["status"] not in STATUS for p in data["projects"]):
        raise SystemExit("portfolio.json has a status this site doesn't know; add it to STATUS")
    gw = fetch_gateway()
    for page in ("trading.html",):
        t = open(page).read()
        if follow_gateway(t, gw) != t:
            open(page, "w").write(follow_gateway(t, gw))
    p = "index.html"
    s = open(p).read()
    open(p, "w").write(follow_gateway(apply(s, md, data), gw))
    print({"badges": bool(md), "projects": len(data["projects"]) if data else 0, "hours": data["hours"]["total"] if data else None})
