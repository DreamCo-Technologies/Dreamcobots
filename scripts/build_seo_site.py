"""Build only the studio showcase and integrate it into existing Buddy Pages."""

import json
import sys
import xml.etree.ElementTree as ET
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from divisions.media_studio.capability_registry import build_capability_catalog
from divisions.media_studio.hollywood_engine import FORMATS
from divisions.media_studio.music_capability_registry import (
    OUTPUTS,
    build_music_capability_catalog,
)

NAV_MOUNT_ID = "nav-placeholder"
URL = "https://dreamco-technologies.github.io/Dreamcobots/hollywood-studio.html"
REPO = "https://github.com/DreamCo-Technologies/Dreamcobots"
TITLE = "Buddy Hollywood Studio | DreamCo Technologies · Irean Jordan"
DESC = "Explore 200 production goals from Irean Jordan at DreamCo Technologies, including local talent consent checks, frame timing and captions for film, games and broadcast."
INTRO = "A producer preparing a dubbed trailer needs to know exactly which performance, language and release window the actor approved. Buddy’s local prototype checks the signed job and file before exporting private production notes. Change the terms and both parties must sign again."
LIMIT = "The 200 entries below describe development goals. A private export covers only the named file or report. Rendering, automated payments, signed C2PA delivery and external certifications remain unverified."


def build(check=False):
    for music in (False, True):
        render(music, check)


def render(music, check):
    name = "Buddy Music Studio" if music else "Buddy Hollywood Studio"
    slug = "music-studio" if music else "hollywood-studio"
    url = URL.replace("hollywood-studio", slug)
    title = TITLE.replace("Buddy Hollywood Studio", name)
    desc = (
        "Explore 200 music production goals by Irean Jordan at DreamCo Technologies. Review consent, royalty splits, PCM files and release metadata offline."
        if music
        else DESC
    )
    intro = (
        "A label can approve a recording and still disagree about the composition. Buddy calculates the two sets of shares independently and records the exact terms a performer and producer signed."
        if music
        else INTRO
    )
    limits = (
        "The catalog describes 200 goals for artists, producers, publishers, labels, sync houses and touring teams. Private exports use supplied material and reviewed records. They do not certify originality, transfer funds, generate vocals or distribute releases."
        if music
        else LIMIT
    )
    catalog = build_music_capability_catalog() if music else build_capability_catalog()
    web = ROOT / "website"
    nav = web / "nav.js"
    sitemap = web / "sitemap.xml"
    source = nav.read_text()
    line = "    { href: 'hollywood-studio.html', label: 'Hollywood Studio' },"
    anchor = "    { href: 'buddy-capabilities.html', label: 'Public Buddy overview' },"
    if line not in source:
        if anchor not in source:
            raise ValueError("Shared navigation anchor missing")
        source = source.replace(anchor, anchor + "\n" + line, 1)
    music_line = "    { href: 'music-studio.html', label: 'Music Studio' },"
    if music_line not in source:
        source = source.replace(line, line + "\n" + music_line, 1)
    xml = sitemap.read_text()
    if url not in xml:
        xml = xml.replace("</urlset>", f"  <url><loc>{url}</loc></url>\n</urlset>")
    if [e.text for e in ET.fromstring(xml).findall(".//{*}loc")].count(url) != 1:
        raise ValueError("Invalid sitemap")
    md = [
        "---",
        f'title: "{title}"',
        f'description: "{desc}"',
        "---",
        "",
        f"# {name}",
        "",
        "Irean Jordan · DreamCo Technologies",
        "",
        intro,
        "",
        limits,
        "",
        f"[Dreamcobots on GitHub]({REPO})",
        "",
    ]
    sections = []
    toc = []
    for i, c in catalog.items():
        section = c.division.replace("_", " ").title() if music else c.section
        goal = "" if music else c.goal
        if not sections or section != sections[-1][0]:
            sections.append((section, []))
            toc.append(f'<a href="#d{i}">{escape(section)}</a>')
            md.extend(["## " + section, ""])
            sections[-1][1].append(f'<h2 id="d{i}">{escape(section)}</h2>')
        status = "Planned"
        if music and i in OUTPUTS:
            status = "Private export · " + OUTPUTS[i].replace("_", " ")
        elif not music and i in FORMATS:
            status = (
                "Private export · "
                + {
                    "7": "split estimates",
                    "11": "JSON evidence",
                    "19": "manifest snapshot",
                    "41": "timing sheet",
                    "61": "exposure sheet",
                    "103": "sample positions",
                    "119": "cue timing and grant shares",
                    "133": "chapter timestamps",
                    "144": "SRT / VTT",
                    "150": "static SVG",
                    "165": "relative viewer counts",
                    "180": "illustrative SVG guide",
                    "194": "manifest snapshot",
                    "200": "manifest and proofs",
                }[str(i)]
            )
        md.extend([f"{i}. **{c.name}** — {goal} _{status}_".replace("—  ", "— "), ""])
        sections[-1][1].append(
            f'<article id="cap-{i}"><span>{i:03}</span><div><h3>{escape(c.name)}</h3>{escape(goal)}</div><small>{status}</small></article>'
        )
    graph = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": title,
        "url": url,
        "description": desc,
        "about": {
            "@type": "SoftwareApplication",
            "name": name,
            "applicationCategory": "MultimediaApplication",
        },
        "publisher": {
            "@type": "Organization",
            "name": "DreamCo Technologies",
            "sameAs": "https://github.com/DreamCo-Technologies",
            "founder": {"@type": "Person", "name": "Irean Jordan"},
        },
    }
    styles = """
body{background:#101619;color:#f9f5ec;font:17px/1.6 system-ui;margin:0}
main{max-width:980px;margin:auto;padding:36px 5%}a,span,small{color:#82e6cd}
nav,aside{display:flex;flex-wrap:wrap;gap:10px 24px}h1{font:normal clamp(48px,8vw,94px)/1 Georgia;letter-spacing:-.04em;margin:30px 0}
h2{font:normal 32px Georgia;margin:56px 0 18px}p{max-width:72ch}h3{margin:0;color:white;font-size:19px}
article{border-top:1px solid #415458;padding:18px 0;display:grid;grid-template-columns:48px 1fr 175px;color:#c6d0d3;gap:12px}
input,select{font:inherit;max-width:100%;padding:10px;margin:10px 0;border-radius:5px}
[hidden]{display:none}@media(max-width:650px){article{grid-template-columns:36px 1fr}small{grid-column:2}}
"""
    navigation = f'<nav><a href="index.html">Overview</a><a href="buddy.html">Buddy OS</a><a href="hollywood-studio.html">Hollywood Studio</a><a href="music-studio.html">Music Studio</a><a href="investors.html">Investors</a><a href="irean-jordan.html">Irean Jordan</a><a href="{REPO}">GitHub</a></nav>'
    html = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<link rel="canonical" href="{url}"><meta name="description" content="{desc}">
<meta name="author" content="Irean Jordan"><meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}"><meta property="og:url" content="{url}">
<script type="application/ld+json">{json.dumps(graph)}</script>
<link rel="stylesheet" href="styles.css"><style>{styles}</style><script src="repository-actions.js" defer></script></head><body><div id="{NAV_MOUNT_ID}"></div><script src="nav.js"></script><main>{navigation}
<h1>{name}</h1><span id="founder">DreamCo Technologies · Founded by Irean Jordan</span>
<p>{intro}</p><p id="investors">{limits}</p>
<h2>Explore 10 production groups</h2><aside>{"".join(toc)}</aside>
<p><input type="search" id="query" aria-label="Search capabilities" placeholder="Search by name or number">
<select id="mode" aria-label="Filter by availability"><option value="">All goals</option><option>Private export</option><option>Planned</option></select> <output id="total">200 results</output></p>
{"".join("<section>" + "".join(rows) + "</section>" for _, rows in sections)}
</main><script>
const q=document.querySelector('#query'), m=document.querySelector('#mode')
function filter(){{
 let n=0
 document.querySelectorAll('section').forEach(s=>{{
 const prev=n
 s.querySelectorAll('article').forEach(a=>{{
 a.hidden=!(a.textContent+' '+s.querySelector('h2').textContent).toLowerCase().includes(q.value.trim().toLowerCase())||!a.querySelector('small').textContent.startsWith(m.value)
 if(!a.hidden)n++
 }})
 s.hidden=prev===n
 }})
 document.querySelector('#total').textContent=n+' results'
}}
q.oninput=m.onchange=filter
document.querySelectorAll('aside a').forEach(a=>a.onclick=()=>{{q.value=m.value='';filter()}})
</script></body></html>
"""
    files = {
        nav: source,
        sitemap: xml,
        web / f"{slug}.html": html,
        ROOT / f"public_docs/{slug}.md": "\n".join(md),
    }
    if music:
        for page, heading, summary, sections in [
            (
                "irean-jordan",
                "Irean Jordan",
                "Irean Jordan founded DreamCo Technologies and leads the design of Buddy, a local-first assistant for creative and technical work.",
                [
                    (
                        "Why local production matters",
                        "A singer’s reference take, a producer’s split sheet and a film’s rough cut can all carry private information. Buddy’s studio tools keep those files on the operator’s machine. This public site contains the catalog only.",
                    ),
                    (
                        "The design principle",
                        "Two people should be able to review the same file and the same terms. In Buddy’s prototype, an artist offers a signed permission and a producer signs acceptance. If the language or destination changes, a new agreement is required.",
                    ),
                    (
                        "Explore the work",
                        "The two studio catalogs distinguish private exports from proposed features. The investor overview explains which parts can be evaluated today.",
                    ),
                ],
            ),
            (
                "investors",
                "Buddy for creative teams",
                "DreamCo Technologies is developing a local production workspace for recording artists, labels, film crews and independent creators.",
                [
                    (
                        "One recording, two sets of rights",
                        "An artist and a label might split a recording 60/40 while the songwriter keeps the publishing share. Buddy checks both totals independently and produces a private statement that accounts for every cent.",
                    ),
                    (
                        "What a pilot can measure",
                        "Run the silent fixture, change one signed term and confirm that export stops. Restore the agreement, export the sheet and reconcile it to the two input pools. Revoke permission and repeat. The workflow produces receipts that can be checked against downloaded files.",
                    ),
                    (
                        "What still needs validation",
                        f"Across 400 catalog entries, {len(OUTPUTS) + len(FORMATS)} have limited private exports. The next checks include real studio identity verification, independent rights review, distributor acceptance and measured audio quality. The prototype does not transfer funds or distribute recordings.",
                    ),
                ],
            ),
        ]:
            destination = URL.replace("hollywood-studio", page)
            if destination not in xml:
                xml = xml.replace(
                    "</urlset>", f"  <url><loc>{destination}</loc></url>\n</urlset>"
                )
            if [e.text for e in ET.fromstring(xml).findall(".//{*}loc")].count(
                destination
            ) != 1:
                raise ValueError("Duplicate page URL")
            info = {
                "@context": "https://schema.org",
                "@type": "ProfilePage" if page == "irean-jordan" else "WebPage",
                "name": heading,
                "url": destination,
                "description": summary,
                "publisher": graph["publisher"],
            }
            if page == "irean-jordan":
                info["mainEntity"] = {
                    **graph["publisher"]["founder"],
                    "jobTitle": "Founder",
                    "worksFor": {
                        "@type": "Organization",
                        "name": "DreamCo Technologies",
                    },
                }
            copy = "".join(
                f"<h2>{escape(h)}</h2><p>{escape(p)}</p>" for h, p in sections
            )
            files[
                web / f"{page}.html"
            ] = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{heading} | DreamCo Technologies</title>
<link rel="canonical" href="{destination}"><meta name="description" content="{escape(summary)}">
<meta name="author" content="Irean Jordan"><script type="application/ld+json">{json.dumps(info)}</script>
<link rel="stylesheet" href="styles.css"><style>{styles}</style><script src="repository-actions.js" defer></script></head><body><div id="{NAV_MOUNT_ID}"></div><script src="nav.js"></script><main>{navigation}<h1>{heading}</h1><p>{escape(summary)}</p>{copy}
<h2>Studio resources</h2><aside><a href="music-studio.html">Music catalog</a><a href="hollywood-studio.html">Hollywood catalog</a><a href="{REPO}/tree/main/divisions/media_studio">Local setup</a></aside>
</main></body></html>
"""
        files[sitemap] = xml
    for path, data in files.items():
        if check:
            if path.read_text() != data:
                raise ValueError(f"Stale {path}")
        else:
            path.parent.mkdir(exist_ok=True)
            path.write_text(data, encoding="utf8")


if __name__ == "__main__":
    build("--check" in sys.argv)
