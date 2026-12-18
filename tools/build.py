#!/usr/bin/env python3
"""Baut Blog, Sitemap, RSS-Feed, robots.txt und llms.txt für vls-media.at.

Artikel liegen als Markdown mit Kopfzeilen in inhalt/blog/*.md. Gebaut werden nur Artikel mit
`status: freigegeben`. Entwürfe liegen außerhalb dieses öffentlichen Repos und kommen nur für eine
lokale Vorschau dazu:

    python3 tools/build.py                       # baut die Seite im Repo
    python3 tools/build.py --entwuerfe DIR --ausgabe /tmp/vorschau   # Vorschau mit Entwürfen, noindex

Kopfzeilen eines Artikels:
    titel, beschreibung (max. 155 Zeichen), keyword, slug, datum (JJJJ-MM-TT), status, bild (optional), bild_alt
Keine Abhängigkeiten außer der Python-Standardbibliothek.
"""
import argparse, datetime as dt, html, json, pathlib, re, shutil, sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = "https://vls-media.at"
NAME = "VLS Social Media"
CAL = "https://calendly.com/stickler-business/new-meeting"
E = html.escape

STATIC_PAGES = [("/", "weekly", "1.0"), ("/blog/", "daily", "0.8")]


# ---------- Markdown (kleine, feste Teilmenge) ----------
def inline(t):
    t = E(t, quote=False)
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<em>\1</em>", t)
    def link(m):
        txt, url = m.group(1), m.group(2)
        ext = url.startswith("http") and not url.startswith(SITE)
        rel = ' target="_blank" rel="noopener"' if ext else ""
        return f'<a href="{url}"{rel}>{txt}</a>'
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, t)


def markdown(md):
    out, para, lst, ltype = [], [], [], None
    def flush():
        nonlocal para, lst, ltype
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>"); para = []
        if lst:
            out.append(f"<{ltype}>" + "".join(f"<li>{inline(i)}</li>" for i in lst) + f"</{ltype}>"); lst = []; ltype = None
    for line in md.splitlines():
        s = line.strip()
        if not s:
            flush(); continue
        m = re.match(r"^(#{2,3})\s+(.*)", s)
        if m:
            flush(); n = len(m.group(1))
            hid = slugify(m.group(2))
            out.append(f'<h{n} id="{hid}">{inline(m.group(2))}</h{n}>'); continue
        m = re.match(r"^[-*]\s+(.*)", s)
        if m:
            if para: flush()
            if ltype not in (None, "ul"): flush()
            ltype = "ul"; lst.append(m.group(1)); continue
        m = re.match(r"^\d+[.)]\s+(.*)", s)
        if m:
            if para: flush()
            if ltype not in (None, "ol"): flush()
            ltype = "ol"; lst.append(m.group(1)); continue
        if s.startswith(">"):
            flush(); out.append("<blockquote><p>" + inline(s.lstrip("> ")) + "</p></blockquote>"); continue
        if lst: flush()
        para.append(s)
    flush()
    return "\n".join(out)


def slugify(t):
    t = t.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        t = t.replace(a, b)
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def lesen(p):
    raw = p.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        sys.exit(f"{p.name}: Kopfzeilen fehlen (--- ... ---)")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1); meta[k.strip()] = v.strip().strip('"')
    for k in ("titel", "beschreibung", "keyword", "datum", "status"):
        if not meta.get(k):
            sys.exit(f"{p.name}: Kopfzeile {k} fehlt")
    meta.setdefault("slug", slugify(meta["titel"]))
    if len(meta["beschreibung"]) > 160:
        print(f"Hinweis {p.name}: Beschreibung hat {len(meta['beschreibung'])} Zeichen, Google zeigt etwa 155.")
    meta["body_md"] = m.group(2)
    meta["datum_obj"] = dt.date.fromisoformat(meta["datum"])
    return meta


# ---------- Vorlagen ----------
CSS = """
body{background:#fff}
.top{background:var(--blau);color:#fff}
.top .wrap{display:flex;align-items:center;justify-content:space-between;height:84px}
.top nav{display:flex;gap:28px;align-items:center;font-weight:600}
.top nav a:not(.btn){text-decoration:none}
.top .logo img{height:30px;width:auto}
.btn-w{background:#fff;color:var(--blau)}
.btn-b{background:var(--blau);color:#fff}
.head{background:var(--blau);color:#fff;padding:40px 0 70px}
.head h1{font-size:clamp(34px,4.2vw,60px);max-width:900px;letter-spacing:-.03em}
.head .meta{margin-top:18px;opacity:.85;font-size:16px}
.crumbs{font-size:15px;opacity:.85;margin-bottom:18px}
.crumbs a{text-decoration:none}
article{width:min(720px,calc(100vw - 40px));margin:0 auto;padding:60px 0 40px}
article h2{font-size:clamp(28px,2.8vw,38px);margin:52px 0 16px;letter-spacing:-.02em}
article h3{font-size:24px;margin:34px 0 10px}
article p,article li{font-size:19px;line-height:1.65;color:#2a2d35}
article p{margin:0 0 18px}
article ul,article ol{padding-left:22px;margin:0 0 20px}
article li{margin-bottom:8px}
article a{color:var(--blau);text-underline-offset:3px}
article blockquote{margin:28px 0;padding:6px 0 6px 22px;border-left:4px solid var(--blau)}
article .lead{font-size:22px;line-height:1.55;color:#111214}
article figure{margin:30px 0}
article figure img{border-radius:18px;width:100%;height:auto}
.cta-box{width:min(720px,calc(100vw - 40px));margin:20px auto 100px;background:var(--blau);color:#fff;border-radius:26px;padding:40px}
.cta-box h2{font-size:clamp(28px,3vw,40px)}
.cta-box p{margin:14px 0 26px;font-size:19px;opacity:.92}
.liste{width:var(--wrap);margin:60px auto 110px;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,340px),1fr));gap:24px}
.liste a{display:block;text-decoration:none;border:2px solid #e6e8ef;border-radius:22px;padding:28px;transition:transform .25s var(--ease),border-color .25s}
.liste a:hover{transform:translateY(-2px);border-color:var(--blau)}
.liste h2{font-size:26px;letter-spacing:-.02em}
.liste p{margin-top:10px;color:#4a4e59;font-size:17px}
.liste time{display:block;margin-top:16px;font-size:14px;color:#6a6f7b}
.leer{width:var(--wrap);margin:60px auto 120px;font-size:20px;color:#4a4e59}
footer{background:#0d0f14;color:#fff;padding:36px 0 44px}
@media (max-width:700px){.top nav a:not(.btn){display:none}.top .logo img{height:24px}}
"""


def seite(titel, beschreibung, canonical, body, ld, rel="../", noindex=False, og_bild=None):
    robots = "noindex,nofollow" if noindex else "index,follow,max-image-preview:large"
    og_bild = og_bild or f"{SITE}/media/img/reels-agentur-wien-vls-social-media.jpg"
    return f"""<!doctype html>
<html lang="de-AT">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(titel)}</title>
<meta name="description" content="{E(beschreibung)}">
<meta name="robots" content="{robots}">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="article"><meta property="og:locale" content="de_AT"><meta property="og:site_name" content="{NAME}">
<meta property="og:url" content="{canonical}"><meta property="og:title" content="{E(titel)}"><meta property="og:description" content="{E(beschreibung)}">
<meta property="og:image" content="{og_bild}"><meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#1a4be0"><link rel="icon" href="{rel}media/img/favicon.png">
<link rel="alternate" type="application/rss+xml" title="{NAME} Blog" href="{SITE}/blog/feed.xml">
<link rel="stylesheet" href="{rel}shared/base.css">
<style>{CSS}</style>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<a class="skip" href="#inhalt">Zum Inhalt</a>
<header class="top"><div class="wrap">
  <a class="logo" href="{rel}" aria-label="{NAME}, Startseite"><img src="{rel}media/img/vls-logo-weiss-nav.png" alt="{NAME}" width="186" height="34"></a>
  <nav aria-label="Hauptmenü"><a class="underline" href="{rel}#reels">Reels</a><a class="underline" href="{rel}#leistungen">Leistungen</a><a class="underline" href="{rel}blog/">Blog</a><a class="btn btn-w" href="{CAL}">Call buchen</a></nav>
</div></header>
<main id="inhalt">
{body}
</main>
<footer><div class="wrap"><p class="footer-line">© {dt.date.today().year} {NAME}, Valentin Stickler, Wien · <a class="underline" href="{rel}#impressum">Impressum</a> · <a class="underline" href="{rel}#datenschutz">Datenschutz</a></p></div></footer>
</body>
</html>
"""


def artikel_html(a, rel, noindex):
    url = f"{SITE}/blog/{a['slug']}/"
    worte = len(re.findall(r"\w+", a["body_md"]))
    minuten = max(1, round(worte / 220))
    datum_de = a["datum_obj"].strftime("%d.%m.%Y")
    bild = ""
    if a.get("bild"):
        bild = f'<figure><img src="{rel}{a["bild"]}" alt="{E(a.get("bild_alt", ""))}" loading="lazy" decoding="async"></figure>'
    body = f"""<div class="head"><div class="wrap">
  <nav class="crumbs" aria-label="Brotkrümel"><a class="underline" href="{rel}">Start</a> / <a class="underline" href="{rel}blog/">Blog</a></nav>
  <h1>{E(a['titel'])}</h1>
  <p class="meta">{datum_de} · {minuten} Minuten Lesezeit · von Valentin Stickler</p>
</div></div>
<article>
{bild}
{markdown(a['body_md'])}
</article>
<aside class="cta-box">
  <h2>Reels für deinen Betrieb in Wien?</h2>
  <p>In 15 Minuten schauen wir, ob es passt, und bringen drei konkrete Ideen für deinen Account mit. Kostenlos.</p>
  <a class="btn btn-w" href="{CAL}">Call buchen</a>
</aside>"""
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "BlogPosting", "headline": a["titel"], "description": a["beschreibung"], "keywords": a["keyword"],
         "datePublished": a["datum"], "dateModified": a.get("geaendert", a["datum"]), "inLanguage": "de-AT",
         "mainEntityOfPage": url, "url": url, "wordCount": worte,
         "image": f"{SITE}/{a['bild']}" if a.get("bild") else f"{SITE}/media/img/reels-agentur-wien-vls-social-media.jpg",
         "author": {"@type": "Person", "@id": f"{SITE}/#valentin", "name": "Valentin Stickler", "url": f"{SITE}/#ueber"},
         "publisher": {"@id": f"{SITE}/#unternehmen", "@type": "Organization", "name": NAME,
                       "logo": {"@type": "ImageObject", "url": f"{SITE}/media/img/vls-logo-weiss-nav.png"}}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Start", "item": f"{SITE}/"},
            {"@type": "ListItem", "position": 2, "name": "Blog", "item": f"{SITE}/blog/"},
            {"@type": "ListItem", "position": 3, "name": a["titel"], "item": url}]}]}
    titel = f"{a['titel']} | {NAME}"
    return seite(titel, a["beschreibung"], url, body, ld, rel=rel, noindex=noindex or a["status"] != "freigegeben")


def blog_index(artikel, rel):
    if artikel:
        karten = "".join(
            f'<a href="{a["slug"]}/"><h2>{E(a["titel"])}</h2><p>{E(a["beschreibung"])}</p>'
            f'<time datetime="{a["datum"]}">{a["datum_obj"].strftime("%d.%m.%Y")}</time></a>' for a in artikel)
        liste = f'<div class="liste">{karten}</div>'
    else:
        liste = '<p class="leer">Die ersten Artikel erscheinen in Kürze.</p>'
    body = f"""<div class="head"><div class="wrap">
  <h1>Blog: Reels und Social Media für Betriebe in Wien</h1>
  <p class="meta">Was wir beim Planen, Drehen und Schneiden von Instagram Reels und TikTok-Videos lernen.</p>
</div></div>
{liste}"""
    ld = {"@context": "https://schema.org", "@type": "Blog", "name": f"{NAME} Blog", "url": f"{SITE}/blog/",
          "inLanguage": "de-AT", "publisher": {"@id": f"{SITE}/#unternehmen"},
          "blogPost": [{"@type": "BlogPosting", "headline": a["titel"], "url": f"{SITE}/blog/{a['slug']}/",
                        "datePublished": a["datum"]} for a in artikel]}
    return seite(f"Blog: Reels und Social Media für Betriebe in Wien | {NAME}",
                 "Tipps, Beispiele und Abläufe rund um Instagram Reels und TikTok-Videos für Betriebe in Wien, aus der Praxis einer Reels-Agentur.",
                 f"{SITE}/blog/", body, ld, rel=rel)


def feed(artikel):
    items = "".join(f"""
  <item><title>{E(a['titel'])}</title><link>{SITE}/blog/{a['slug']}/</link><guid>{SITE}/blog/{a['slug']}/</guid>
  <pubDate>{dt.datetime.combine(a['datum_obj'], dt.time(8)).strftime('%a, %d %b %Y %H:%M:%S +0100')}</pubDate>
  <description>{E(a['beschreibung'])}</description></item>""" for a in artikel)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
  <title>{NAME} Blog</title><link>{SITE}/blog/</link><language>de-at</language>
  <description>Reels und Social Media für Betriebe in Wien</description>{items}
</channel></rss>
"""


def sitemap(artikel):
    heute = dt.date.today().isoformat()
    urls = [(SITE + p, f, pr, heute) for p, f, pr in STATIC_PAGES]
    urls += [(f"{SITE}/blog/{a['slug']}/", "monthly", "0.7", a.get("geaendert", a["datum"])) for a in artikel]
    rows = "".join(f"\n  <url><loc>{u}</loc><lastmod>{lm}</lastmod><changefreq>{f}</changefreq><priority>{pr}</priority></url>"
                   for u, f, pr, lm in urls)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{rows}\n</urlset>\n'


ROBOTS = f"""# Alle Suchmaschinen und KI-Assistenten dürfen die Seite lesen.
User-agent: *
Allow: /
Disallow: /tools/
Disallow: /inhalt/

User-agent: Googlebot
Allow: /
User-agent: Bingbot
Allow: /
User-agent: GPTBot
Allow: /
User-agent: OAI-SearchBot
Allow: /
User-agent: ChatGPT-User
Allow: /
User-agent: ClaudeBot
Allow: /
User-agent: Claude-SearchBot
Allow: /
User-agent: PerplexityBot
Allow: /
User-agent: Google-Extended
Allow: /

Sitemap: {SITE}/sitemap.xml
"""


def llms(artikel):
    blog = "\n".join(f"- [{a['titel']}]({SITE}/blog/{a['slug']}/): {a['beschreibung']}" for a in artikel) or "- Noch keine Artikel."
    return f"""# {NAME}

> Reels-Agentur in Wien. Wir planen, drehen und schneiden Instagram Reels und TikTok-Videos für inhabergeführte Betriebe in Wien, zum Beispiel Kosmetik- und Nagelstudios, Friseure, Barbershops sowie Musik-, Tanz- und Sportschulen.

Gründer ist Valentin Stickler, der auch bei Live-Sportproduktionen fürs Fernsehen schneidet (ORF, Sky Sport Austria, Uppercut Broadcast). Seine Reels kamen 2026 zusammen auf über 4,4 Millionen Aufrufe, das stärkste auf 729.121. Kunden und Projekte: Viral House (Bubble Planet, House of Banksy, KiK), doc2you, Music & Media School.

Arbeitsweise: Formate nach Vorlagen, die nachweislich besser liefen als der Rest ihres Kanals; TMB-Funnel aus Reels für Reichweite, Vertrauen und Angebot; Dreh vor Ort im Betrieb; Schnitt mit Untertiteln; Posting nach Plan. Einstieg ist ein 2-Wochen-Test mit 10 bis 14 fertig geschnittenen Reels, ohne Abo.

## Seiten
- [Startseite]({SITE}/): Leistungen, zehn Reels mit Aufrufzahlen, häufige Fragen, Kontakt
- [Blog]({SITE}/blog/): Artikel zu Reels und Social Media für Betriebe in Wien

## Blog
{blog}

## Kontakt
- Termin: {CAL}
- Ort: Wien, Österreich
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entwuerfe", help="Ordner mit Entwürfen (nur für die Vorschau)")
    ap.add_argument("--ausgabe", help="Vorschau-Ordner; ohne Angabe wird ins Repo gebaut")
    args = ap.parse_args()

    quellen = sorted(p for p in (ROOT / "inhalt" / "blog").glob("*.md") if p.name != "README.md")
    artikel = [lesen(p) for p in quellen]
    artikel = [a for a in artikel if a["status"] == "freigegeben" and a["datum_obj"] <= dt.date.today()]
    vorschau = []
    if args.entwuerfe:
        vorschau = [lesen(p) for p in sorted(pathlib.Path(args.entwuerfe).expanduser().glob("*.md"))]

    ziel = ROOT
    if args.ausgabe:
        ziel = pathlib.Path(args.ausgabe).expanduser().resolve()
        if ziel.exists():
            shutil.rmtree(ziel)
        shutil.copytree(ROOT, ziel, ignore=shutil.ignore_patterns(".git", "tools", "inhalt"))

    slugs = [a["slug"] for a in artikel + vorschau]
    if len(slugs) != len(set(slugs)):
        sys.exit("Zwei Artikel haben denselben slug.")

    blog = ziel / "blog"
    # alte Artikelordner entfernen, damit gelöschte Artikel verschwinden
    if blog.exists():
        for d in blog.iterdir():
            if d.is_dir():
                shutil.rmtree(d)
    blog.mkdir(exist_ok=True)

    alle = sorted(artikel, key=lambda a: a["datum"], reverse=True)
    for a in alle + vorschau:
        d = blog / a["slug"]; d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(artikel_html(a, "../../", noindex=a in vorschau), encoding="utf-8")
    liste = sorted(alle + vorschau, key=lambda a: a["datum"], reverse=True) if args.ausgabe else alle
    (blog / "index.html").write_text(blog_index(liste, "../"), encoding="utf-8")
    (blog / "feed.xml").write_text(feed(alle), encoding="utf-8")
    (ziel / "sitemap.xml").write_text(sitemap(alle), encoding="utf-8")
    (ziel / "robots.txt").write_text(ROBOTS, encoding="utf-8")
    (ziel / "llms.txt").write_text(llms(alle), encoding="utf-8")
    print(f"gebaut: {len(alle)} freigegebene Artikel, {len(vorschau)} Entwürfe in der Vorschau, Ziel {ziel}")


if __name__ == "__main__":
    main()
