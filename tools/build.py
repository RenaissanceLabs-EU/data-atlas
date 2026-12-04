#!/usr/bin/env python3
"""Static site generator for Open Data Atlas (data.renaissancelabs.eu)."""
import csv
import html
import json
import os
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO_URL = "https://github.com/RenaissanceLabs-EU/data-atlas"
STAGE_FORM_LABELS = {
    "pretraining": "Pretraining",
    "sft": "SFT / Instruction",
    "preference": "Preference / DPO",
    "reasoning": "Reasoning / RL",
    "eval": "Evaluation",
    "speech": "Speech / Audio",
}


def issue_add_url(language="", stage_id="", title_hint=""):
    params = {"template": "add-dataset.yml"}
    if title_hint:
        params["title"] = f"[Dataset] {title_hint}"
    if language:
        params["language"] = language
    if stage_id and stage_id in STAGE_FORM_LABELS:
        params["stage"] = STAGE_FORM_LABELS[stage_id]
    return f"{REPO_URL}/issues/new?{urllib.parse.urlencode(params)}"


def issue_fix_url(page_url="/", title_hint=""):
    params = {
        "template": "update-or-fix.yml",
        "page-url": f"https://data.renaissancelabs.eu{page_url}",
    }
    if title_hint:
        params["title"] = f"[Update] {title_hint}"
    return f"{REPO_URL}/issues/new?{urllib.parse.urlencode(params)}"


PR_EDIT_URL = f"{REPO_URL}/edit/main/data/curated/flagship.json"
CONTRIBUTING_URL = f"{REPO_URL}/blob/main/CONTRIBUTING.md"
TAXONOMY = json.load(open(os.path.join(ROOT, "data", "taxonomy.json"), encoding="utf-8"))
MINED = json.load(open(os.path.join(ROOT, "data", "mined.json"), encoding="utf-8"))
CURATED_PATH = os.path.join(ROOT, "data", "curated", "flagship.json")
CURATED = json.load(open(CURATED_PATH, encoding="utf-8")) if os.path.exists(CURATED_PATH) else {"languages": {}}

STAGES = TAXONOMY["stages"]
STAGE_MAP = {s["id"]: s for s in STAGES}
DOMAINS = TAXONOMY["extra_tags"]["domains"]


def esc(s):
    return html.escape(str(s or ""), quote=True)


def fmt_num(n):
    n = int(n or 0)
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n/1_000:.1f}k"
    return str(n)


def page_shell(title, desc, body, active="map", extra_scripts="", page_url="/", og_image="home.jpg"):
    nav_items = [
        ("/", "Atlas", "map"),
        ("/gaps/", "Data Gaps", "gaps"),
        (issue_add_url(), "Suggest Dataset ↗", "contribute"),
        ("https://labs.renaissancelabs.eu/", "Labs Atlas ↗", "labs"),
        ("https://renaissancelabs.eu/", "Renaissance Labs ↗", "main"),
    ]
    nav_html = "".join(
        f'<a href="{href}" class="{"active" if key == active else ""}"'
        + (' target="_blank" rel="noopener"' if href.startswith("http") else "")
        + f">{label}</a>"
        for href, label, key in nav_items
    )
    full_title = "Open Data Atlas · Renaissance Labs" if title == "Open Data Atlas" else f"{title} · Open Data Atlas"
    og_file = og_image if os.path.exists(os.path.join(ROOT, "assets", "og", og_image)) else "home.jpg"
    abs_url = f"https://data.renaissancelabs.eu{page_url}"
    abs_og = f"https://data.renaissancelabs.eu/assets/og/{og_file}"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(full_title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="icon" href="/assets/mark.png" type="image/png">
<link rel="canonical" href="{esc(abs_url)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Open Data Atlas">
<meta property="og:title" content="{esc(full_title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(abs_url)}">
<meta property="og:image" content="{esc(abs_og)}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(full_title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{esc(abs_og)}">
<link rel="stylesheet" href="/styles.css">
</head>
<body>
<header class="bar">
  <a class="brand" href="/"><b>Open Data Atlas</b><small>by Renaissance Labs</small></a>
  <nav class="nav">{nav_html}</nav>
</header>
<main>{body}</main>
<footer class="foot">
  <div class="wrap">
    <p><b>Open Data Atlas</b> by <a href="https://renaissancelabs.eu" target="_blank" rel="noopener">Renaissance Labs</a> · Built from public Hugging Face Hub metadata (snapshot {esc(MINED["crawl_date"])}) + editorial curation. Companion to <a href="https://labs.renaissancelabs.eu" target="_blank" rel="noopener">Open Labs Atlas</a>.</p>
    <p style="margin-top:6px"><a href="/datasets.csv">datasets.csv</a> · <a href="/data/atlas.json">atlas.json</a> · <a href="/llms.txt">llms.txt</a> · <a href="{esc(issue_add_url())}" target="_blank" rel="noopener">Suggest a dataset ↗</a> · <a href="{esc(CONTRIBUTING_URL)}" target="_blank" rel="noopener">Contribute via PR ↗</a> · <a href="{REPO_URL}" target="_blank" rel="noopener">GitHub ↗</a></p>
  </div>
</footer>
{extra_scripts}
</body>
</html>
"""


def render_dataset_row(d, is_flagship=False):
    url = d.get("url") or f"https://huggingface.co/datasets/{d['id']}"
    prov = d.get("provenance") or "native"
    prov_bucket = "native" if prov.startswith("native") else prov
    lic_cls = d.get("license_class") or "none"
    is_perm = "1" if lic_cls in ("permissive", "sharealike") else "0"
    doms = d.get("domains") or []

    tags = []
    if is_flagship:
        tags.append('<span class="tag t-flag">Curated flagship</span>')
    prov_cls = "t-perm" if prov_bucket == "native" else ""
    tags.append(f'<span class="tag {prov_cls}">{esc(prov)}</span>')
    lic = d.get("license") or lic_cls or ""
    if lic and lic not in ("unknown", "none"):
        cls = "t-perm" if is_perm == "1" else ""
        tags.append(f'<span class="tag {cls}">{esc(lic)}</span>')
    for dom in doms[:3]:
        tags.append(f'<span class="tag">#{esc(dom)}</span>')
    if d.get("lab_id"):
        tags.append(
            f'<a class="tag t-lab" href="https://labs.renaissancelabs.eu/labs/{esc(d["lab_id"])}/" target="_blank" rel="noopener">{esc(d["lab_name"])} ↗</a>'
        )
    nums = []
    if d.get("rows"):
        nums.append(f"{fmt_num(d['rows'])} rows")
    if d.get("downloads"):
        nums.append(f"{fmt_num(d['downloads'])} dl/mo")
    if d.get("likes"):
        nums.append(f"♥ {d['likes']}")
    note_html = f'<p class="ds-note">{esc(d["note"])}</p>' if d.get("note") else ""
    return f"""<div class="ds-row {"flagship" if is_flagship else ""}" data-prov="{esc(prov_bucket)}" data-perm="{is_perm}" data-flag="{"1" if is_flagship else "0"}" data-domains="{esc(",".join(doms))}">
  <div>
    <a class="ds-title" href="{url}" target="_blank" rel="noopener">{esc(d["id"])}</a>
    {note_html}
    <div class="tags">{"".join(tags)}</div>
  </div>
  <div class="ds-nums">{" · ".join(nums)}</div>
</div>"""


DETAIL_FILTER_JS = """<script>
(function(){
  const bar = document.getElementById('detail-filters');
  if (!bar) return;
  const rows = Array.from(document.querySelectorAll('.ds-row'));
  const countEl = document.getElementById('filter-count');
  let prov = 'all', dom = 'all', permOnly = false, flagOnly = false;
  function apply(){
    let shown = 0;
    rows.forEach(r => {
      const okProv = prov === 'all' || r.dataset.prov === prov;
      const okPerm = !permOnly || r.dataset.perm === '1';
      const okFlag = !flagOnly || r.dataset.flag === '1';
      const rdoms = (r.dataset.domains || '').split(',').filter(Boolean);
      const okDom = dom === 'all' || rdoms.includes(dom);
      const vis = okProv && okPerm && okFlag && okDom;
      r.hidden = !vis;
      if (vis) shown++;
    });
    if (countEl) countEl.textContent = shown + ' of ' + rows.length + ' datasets shown';
  }
  bar.querySelectorAll('[data-f-prov]').forEach(b => b.addEventListener('click', () => {
    prov = b.dataset.fProv;
    bar.querySelectorAll('[data-f-prov]').forEach(x => x.classList.toggle('active', x === b));
    apply();
  }));
  bar.querySelectorAll('[data-f-dom]').forEach(b => b.addEventListener('click', () => {
    dom = b.dataset.fDom;
    bar.querySelectorAll('[data-f-dom]').forEach(x => x.classList.toggle('active', x === b));
    apply();
  }));
  const pBtn = document.getElementById('f-perm');
  if (pBtn) pBtn.addEventListener('click', () => { permOnly = !permOnly; pBtn.classList.toggle('active', permOnly); apply(); });
  const fBtn = document.getElementById('f-flag');
  if (fBtn) fBtn.addEventListener('click', () => { flagOnly = !flagOnly; fBtn.classList.toggle('active', flagOnly); apply(); });
  apply();
})();
</script>"""


def render_detail_filter_bar(present_domains):
    dom_pills = '<button class="pill active" data-f-dom="all" type="button">All domains</button>' + "".join(
        f'<button class="pill" data-f-dom="{esc(d)}" type="button">#{esc(d)}</button>'
        for d in sorted(present_domains)
    )
    return f"""<div id="detail-filters" style="background:var(--paper-deep);border:1px solid var(--rule);border-radius:12px;padding:14px 16px;margin:18px 0 6px">
  <div style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:10px;margin-bottom:8px">
    <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">
      <span style="font-size:12px;color:var(--ink-soft);font-weight:600;margin-right:2px">Provenance:</span>
      <button class="pill active" data-f-prov="all" type="button">All</button>
      <button class="pill" data-f-prov="native" type="button">Native only</button>
      <button class="pill" data-f-prov="synthetic" type="button">Synthetic</button>
      <button class="pill" data-f-prov="translated" type="button">Translated</button>
      <button class="pill" id="f-perm" type="button">Permissive licence</button>
      <button class="pill" id="f-flag" type="button">Curated flagship</button>
    </div>
    <span id="filter-count" style="font-size:12.5px;color:var(--ink-soft)"></span>
  </div>
  <div style="display:flex;flex-wrap:wrap;gap:6px;align-items:center">{dom_pills}</div>
</div>"""


def build_language_page(lang, curated):
    code = lang["code"]
    cur = curated.get(code, {})
    summary = cur.get("editorial_summary") or (
        f"{lang['name']} ({lang['native_name']}, ~{lang['speakers_m']}M speakers) has "
        f"{lang['total_datasets']:,} indexed open datasets on Hugging Face, with readiness "
        f"{lang['readiness']}/6 across the core LLM training stages."
    )

    # Countries spoken in
    c_chips = []
    for cid in lang["countries"]:
        c = MINED["countries"].get(cid)
        if c:
            c_chips.append(f'<a class="lab-chip" href="/countries/{esc(c["slug"])}/">{esc(c["name"])}</a>')

    # 6-stage scorecard
    sc_items = []
    for s in STAGES:
        st = lang["stages"][s["id"]]
        sc_items.append(f"""<div class="sc-item">
  <b>{esc(s["label"])}</b>
  <span class="sdot s-{st["status"]}">{st["status"].title()}</span>
  <small>{st["focused"]} focused · {st["permissive_focused"]} permissive</small>
</div>""")

    # Gaps box
    gaps = list(cur.get("gaps") or [])
    for ms in lang["missing_stages"]:
        lbl = STAGE_MAP[ms]["label"]
        line = f"Missing dedicated open {lbl} datasets (0 permissive focused datasets indexed on Hugging Face)."
        if not any(lbl.lower() in g.lower() or ms in g.lower() for g in gaps):
            gaps.append(line)
    lang_label = f"{lang['name']} ({code})"
    add_lang_url = issue_add_url(language=lang_label, title_hint=f"{lang['name']}: ")
    fix_lang_url = issue_fix_url(page_url=f"/languages/{code}/", title_hint=f"{lang['name']}: ")

    gap_html = ""
    if gaps:
        li = "".join(f"<li>{esc(g)}</li>" for g in gaps)
        gap_html = f"""<section class="gap-box">
  <h2>What’s missing for {esc(lang["name"])}</h2>
  <ul>{li}</ul>
  <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px">
    <a class="btn" style="margin-top:0" href="{esc(add_lang_url)}" target="_blank" rel="noopener">+ Suggest a {esc(lang["name"])} dataset ↗</a>
    <a class="btn-ghost" href="{esc(PR_EDIT_URL)}" target="_blank" rel="noopener">Edit via PR ↗</a>
    <a class="btn-ghost" href="{esc(fix_lang_url)}" target="_blank" rel="noopener">Report a correction ↗</a>
  </div>
</section>"""

    else:
        gap_html = f"""<div style="display:flex;flex-wrap:wrap;gap:8px;margin:16px 0">
  <a class="btn-ghost" href="{esc(add_lang_url)}" target="_blank" rel="noopener">+ Suggest a {esc(lang["name"])} dataset ↗</a>
  <a class="btn-ghost" href="{esc(PR_EDIT_URL)}" target="_blank" rel="noopener">Edit via PR ↗</a>
  <a class="btn-ghost" href="{esc(fix_lang_url)}" target="_blank" rel="noopener">Report a correction ↗</a>
</div>"""
    cur_by_stage = {s["id"]: [] for s in STAGES}
    for fds in cur.get("flagship", []):
        if fds["stage"] in cur_by_stage:
            cur_by_stage[fds["stage"]].append(fds)

    # Per-stage sections
    stage_secs = []
    present_domains = set()
    for s in STAGES:
        sid = s["id"]
        st = lang["stages"][sid]
        rows = []
        seen = set()
        for fds in cur_by_stage[sid]:
            seen.add(fds["id"])
            present_domains.update(fds.get("domains") or [])
            rows.append(render_dataset_row(fds, is_flagship=True))
        for mds in st["datasets"]:
            if mds["id"] in seen:
                continue
            present_domains.update(mds.get("domains") or [])
            rows.append(render_dataset_row(mds, is_flagship=False))
        add_stage_url = issue_add_url(language=lang_label, stage_id=sid, title_hint=f"{lang['name']} {s['short']}: ")
        if not rows:
            rows.append(f'<p class="card-meta">No focused open datasets indexed for {esc(s["label"])} yet. <a href="{esc(add_stage_url)}" target="_blank" rel="noopener" style="color:var(--gold);font-weight:500">Suggest one on GitHub ↗</a></p>')
        stage_secs.append(f"""<section class="stage-sec" id="stage-{sid}">
  <div class="stage-sec-head">
    <h2>{esc(s["label"])}</h2>
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
      <span class="sdot s-{st["status"]}">{st["status"].title()} · {st["native_permissive"]} native permissive</span>
      <a href="{esc(add_stage_url)}" target="_blank" rel="noopener" style="font-size:12.5px;color:var(--ink-soft);text-decoration:none;border:1px solid var(--rule);border-radius:99px;padding:3px 10px">+ Suggest ↗</a>
    </div>
  </div>
  <p class="card-meta" style="margin-bottom:12px">{esc(s["description"])}</p>
  <div class="ds-list">{"".join(rows)}</div>
</section>""")

    body = f"""<div class="wrap" style="padding-top:32px">
  <div class="crumb"><a href="/">Open Data Atlas</a> / Languages / {esc(lang["name"])}</div>
  <span class="eyebrow">Language · ISO {esc(code)} · ~{lang["speakers_m"]}M speakers · Native readiness {lang["native_readiness"]}/6</span>
  <h1>{esc(lang["name"])} <span style="color:var(--ink-soft);font-size:0.65em">({esc(lang["native_name"])})</span></h1>
  <p class="lede">{esc(summary)}</p>
  <div class="labs-row" style="margin-top:16px">{"".join(c_chips)}</div>
  <div class="scorecard">{"".join(sc_items)}</div>
  {gap_html}
  {render_detail_filter_bar(present_domains)}
  {"".join(stage_secs)}
</div>"""
    return page_shell(f"{lang['name']} Open AI Data", summary, body, active="map", extra_scripts=DETAIL_FILTER_JS, page_url=f"/languages/{code}/", og_image=f"lang-{code}.jpg")


def build_country_page(country, curated):
    plangs = [MINED["languages"][lc] for lc in country["primary_languages"] if lc in MINED["languages"]]
    all_langs = [MINED["languages"][lc] for lc in country["languages"] if lc in MINED["languages"]]
    lang_chips = "".join(
        f'<a class="lab-chip" href="/languages/{esc(l["code"])}/"><b>{esc(l["name"])}</b> ({l["readiness"]}/6)</a>'
        for l in all_langs
    )

    sc_items = []
    for s in STAGES:
        st_val = country["stages"][s["id"]]
        sc_items.append(f"""<div class="sc-item">
  <b>{esc(s["label"])}</b>
  <span class="sdot s-{st_val}">{st_val.title()}</span>
</div>""")

    # Combine editorial & auto gaps from primary languages
    gaps = []
    for l in plangs:
        cur = curated.get(l["code"], {})
        for g in cur.get("gaps", []):
            gaps.append(f"[{l['name']}] {g}")
    for ms in country["missing_stages"]:
        lbl = STAGE_MAP[ms]["label"]
        gaps.append(f"No strong or partial dedicated {lbl} open data across primary local languages.")
    country_lang_hint = ", ".join(f"{l['name']} ({l['code']})" for l in plangs[:3])
    country_hint = f"{country_lang_hint} · {country['name']}" if country_lang_hint else country["name"]
    add_country_url = issue_add_url(language=country_hint, title_hint=f"{country['name']}: ")
    fix_country_url = issue_fix_url(page_url=f"/countries/{country['slug']}/", title_hint=f"{country['name']}: ")

    gap_html = ""
    if gaps:
        li = "".join(f"<li>{esc(g)}</li>" for g in gaps[:8])
        gap_html = f"""<section class="gap-box">
  <h2>What’s missing in {esc(country["name"])}</h2>
  <ul>{li}</ul>
  <div style="display:flex;flex-wrap:wrap;gap:8px;margin-top:12px">
    <a class="btn" style="margin-top:0" href="{esc(add_country_url)}" target="_blank" rel="noopener">+ Submit a dataset for {esc(country["name"])} ↗</a>
    <a class="btn-ghost" href="{esc(PR_EDIT_URL)}" target="_blank" rel="noopener">Edit via PR ↗</a>
    <a class="btn-ghost" href="{esc(fix_country_url)}" target="_blank" rel="noopener">Report a correction ↗</a>
  </div>
</section>"""

    else:
        gap_html = f"""<div style="display:flex;flex-wrap:wrap;gap:8px;margin:16px 0">
  <a class="btn-ghost" href="{esc(add_country_url)}" target="_blank" rel="noopener">+ Submit a dataset for {esc(country["name"])} ↗</a>
  <a class="btn-ghost" href="{esc(PR_EDIT_URL)}" target="_blank" rel="noopener">Edit via PR ↗</a>
  <a class="btn-ghost" href="{esc(fix_country_url)}" target="_blank" rel="noopener">Report a correction ↗</a>
</div>"""

    # Local labs from Open Labs Atlas
    labs_html = ""
    if country["labs"]:
        lchips = "".join(
            f'<a class="lab-chip" href="https://labs.renaissancelabs.eu/labs/{esc(lb["id"])}/" target="_blank" rel="noopener">{esc(lb["name"])} · {esc(lb["city"])} ↗</a>'
            for lb in country["labs"]
        )
        labs_html = f"""<section style="margin:24px 0">
  <span class="eyebrow">Open AI labs in {esc(country["name"])} (from Open Labs Atlas)</span>
  <div class="labs-row">{lchips}</div>
</section>"""

    # Top datasets per stage across primary languages
    stage_secs = []
    present_domains = set()
    for s in STAGES:
        sid = s["id"]
        rows = []
        seen = set()
        for l in plangs:
            for fds in curated.get(l["code"], {}).get("flagship", []):
                if fds["stage"] == sid and fds["id"] not in seen:
                    seen.add(fds["id"])
                    present_domains.update(fds.get("domains") or [])
                    rows.append(render_dataset_row(fds, is_flagship=True))
        for l in plangs:
            for mds in l["stages"][sid]["datasets"][:4]:
                if mds["id"] not in seen:
                    seen.add(mds["id"])
                    present_domains.update(mds.get("domains") or [])
                    rows.append(render_dataset_row(mds, is_flagship=False))
        add_cstage_url = issue_add_url(language=country_hint, stage_id=sid, title_hint=f"{country['name']} {s['short']}: ")
        if not rows:
            rows.append(f'<p class="card-meta">No focused open {esc(s["label"])} datasets indexed yet. <a href="{esc(add_cstage_url)}" target="_blank" rel="noopener" style="color:var(--gold);font-weight:500">Suggest one on GitHub ↗</a></p>')
        stage_secs.append(f"""<section class="stage-sec" id="stage-{sid}">
  <div class="stage-sec-head">
    <h2>{esc(s["label"])}</h2>
    <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap">
      <span class="sdot s-{country["stages"][sid]}">{country["stages"][sid].title()}</span>
      <a href="{esc(add_cstage_url)}" target="_blank" rel="noopener" style="font-size:12.5px;color:var(--ink-soft);text-decoration:none;border:1px solid var(--rule);border-radius:99px;padding:3px 10px">+ Suggest ↗</a>
    </div>
  </div>
  <div class="ds-list">{"".join(rows[:6])}</div>
</section>""")

    lede = (
        f"Sovereign open AI data readiness for {country['name']}: {country['readiness']}/6 overall "
        f"({country['native_readiness']}/6 native-only) across {', '.join(l['name'] for l in plangs) or 'no primary language mapped yet'}."
    )
    body = f"""<div class="wrap" style="padding-top:32px">
  <div class="crumb"><a href="/">Open Data Atlas</a> / Countries / {esc(country["name"])}</div>
  <span class="eyebrow">Country Readiness · {country["readiness"]} / 6 overall · {country["native_readiness"]} / 6 native-only</span>
  <h1>{esc(country["name"])}</h1>
  <p class="lede">{esc(lede)}</p>
  <div class="labs-row" style="margin-top:16px">{lang_chips}</div>
  <div class="scorecard">{"".join(sc_items)}</div>
  {gap_html}
  {labs_html}
  {render_detail_filter_bar(present_domains)}
  {"".join(stage_secs)}
</div>"""
    return page_shell(f"{country['name']} Open AI Data", lede, body, active="map", extra_scripts=DETAIL_FILTER_JS, page_url=f"/countries/{country['slug']}/", og_image=f"country-{country['slug']}.jpg")


def build_gaps_page():
    # Rank languages by impact of missing stages: speakers * missing_count
    langs = list(MINED["languages"].values())
    langs.sort(key=lambda l: (len(l["missing_stages"]) * l["speakers_m"], -l["readiness"]), reverse=True)
    rows = []
    for l in langs:
        if not l["missing_stages"]:
            continue
        miss_badges = "".join(f'<span class="sdot s-missing" style="margin-right:4px">{esc(STAGE_MAP[m]["short"])}</span>' for m in l["missing_stages"])
        add_row_url = issue_add_url(language=f"{l['name']} ({l['code']})", stage_id=l["missing_stages"][0], title_hint=f"{l['name']}: ")
        rows.append(f"""<tr>
  <td><a href="/languages/{esc(l["code"])}/"><b>{esc(l["name"])}</b></a> <small style="color:var(--ink-soft)">({esc(l["native_name"])})</small></td>
  <td>~{l["speakers_m"]}M</td>
  <td>{l["readiness"]} / 6</td>
  <td>{miss_badges}</td>
  <td>{l["total_datasets"]:,}</td>
  <td><a href="{esc(add_row_url)}" target="_blank" rel="noopener" style="font-size:12.5px;color:var(--gold);white-space:nowrap;font-weight:500">+ Suggest ↗</a></td>
</tr>""")

    # Stage-level global gap summary
    stage_cards = []
    total_langs = len(langs)
    for s in STAGES:
        miss_n = sum(1 for l in langs if l["stages"][s["id"]]["status"] == "missing")
        strong_n = sum(1 for l in langs if l["stages"][s["id"]]["status"] == "strong")
        cls = "s-missing" if miss_n > 0 else "s-strong"
        stage_cards.append(f"""<div class="sc-item">
  <b>{esc(s["label"])}</b>
  <span class="sdot {cls}" style="white-space:nowrap">{miss_n}/{total_langs} missing</span>
  <small>{strong_n} strong</small>
</div>""")

    body = f"""<div class="wrap" style="padding-top:36px">
  <span class="eyebrow">Global Sovereign Data Gaps</span>
  <h1>Where open AI data is missing</h1>
  <p class="lede">Ranked by speaker population × missing post-training stages across {total_langs} indexed languages. Most of the world’s languages still lack dedicated open Preference/DPO and Reasoning datasets.</p>
  <div class="scorecard">{"".join(stage_cards)}</div>
  <div class="gap-box" style="margin-bottom:24px;display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:14px">
    <div>
      <h2 style="margin-bottom:4px">Know an open dataset that fills one of these gaps?</h2>
      <p class="card-meta" style="margin:0">Submit a dataset in 30 seconds via GitHub Issue, or open a PR directly to <code>data/curated/flagship.json</code>.</p>
    </div>
    <div style="display:flex;flex-wrap:wrap;gap:8px">
      <a class="btn" style="margin-top:0" href="{esc(issue_add_url())}" target="_blank" rel="noopener">+ Suggest a dataset ↗</a>
      <a class="btn-ghost" href="{esc(CONTRIBUTING_URL)}" target="_blank" rel="noopener">Contribute via PR ↗</a>
    </div>
  </div>
  <table class="tbl">
    <thead><tr><th>Language</th><th>Speakers</th><th>Readiness</th><th>Missing Stages</th><th>HF Datasets</th><th>Contribute</th></tr></thead>
    <tbody>{"".join(rows)}</tbody>
  </table>
</div>"""
    return page_shell("Global Open Data Gaps", "Where high-quality open AI training data is missing across languages and countries.", body, active="gaps", page_url="/gaps/", og_image="gaps.jpg")


def build_index():
    langs = MINED["languages"]
    countries = MINED["countries"]
    covered_countries = sum(1 for c in countries.values() if c["primary_languages"])
    pref_missing = sum(1 for l in langs.values() if l["stages"]["preference"]["status"] == "missing")
    reas_missing = sum(1 for l in langs.values() if l["stages"]["reasoning"]["status"] == "missing")

    stage_pills = '<button class="pill active" data-stage="all">All Stages</button>' + "".join(
        f'<button class="pill" data-stage="{s["id"]}">{esc(s["label"])}</button>' for s in STAGES
    )
    domain_pills = '<button class="pill active" data-domain="all">All domains</button>' + "".join(
        f'<button class="pill" data-domain="{d}">#{esc(d)}</button>' for d in DOMAINS[:9]
    )

    body = f"""<section class="hero">
  <div class="wrap">
    <span class="eyebrow">Renaissance Labs · Sovereign AI Data Map</span>
    <h1>The world’s open AI data—and what is missing.</h1>
    <p class="lede">High-quality open datasets organized by <b>country</b>, <b>language</b>, and <b>training stage</b> (pretraining through post-training &amp; RL)—built from 1.15M Hugging Face datasets to spotlight real gaps.</p>
    <div class="stats-strip">
      <div class="stat"><b>{covered_countries}</b><span>Countries mapped</span></div>
      <div class="stat"><b>{len(langs)}</b><span>Languages indexed</span></div>
      <div class="stat"><b>{MINED["indexed_open_datasets"]:,}</b><span>Open datasets analysed</span></div>
      <div class="stat"><b>{pref_missing}/{len(langs)}</b><span>Languages missing DPO data</span></div>
      <div class="stat"><b>{reas_missing}/{len(langs)}</b><span>Languages missing Reasoning data</span></div>
    </div>
  </div>
</section>

<div class="wrap">
  <div class="map-shell">
    <div class="controls">
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <div class="seg" role="tablist" aria-label="Map mode">
          <button id="mode-country" class="active" type="button">By Country</button>
          <button id="mode-language" type="button">By Language</button>
        </div>
        <button id="native-toggle" class="pill" type="button" title="Exclude translated and synthetic datasets from readiness scores">Native data only</button>
      </div>
      <div class="stage-bar" role="group" aria-label="Training stage">{stage_pills}</div>
    </div>
    <div class="lang-picker" id="lang-picker" hidden>
      <label for="lang-select"><b>Highlight language:</b></label>
      <select id="lang-select"></select>
      <a id="lang-page-link" href="/languages/sv/" style="font-weight:500;color:var(--gold)">Open Swedish page →</a>
    </div>
    <div class="region-bar">
      <div class="region-pills" role="group" aria-label="Zoom to region">
        <span style="color:var(--ink-soft);font-weight:500;margin-right:4px">Zoom:</span>
        <button class="pill active" data-region="world" type="button">World</button>
        <button class="pill" data-region="europe" type="button">Europe</button>
        <button class="pill" data-region="africa" type="button">Africa</button>
        <button class="pill" data-region="south-america" type="button">South America</button>
        <button class="pill" data-region="north-america" type="button">North America</button>
        <button class="pill" data-region="middle-east" type="button">Middle East</button>
        <button class="pill" data-region="asia" type="button">Asia</button>
        <button class="pill" data-region="oceania" type="button">Oceania</button>
      </div>
      <span style="font-size:12px;color:var(--ink-soft)">Click a country to zoom &amp; inspect datasets</span>
    </div>
    <div class="map-stage" id="map-stage">
      <div class="zoom-btns" aria-label="Map zoom controls">
        <button id="zoom-in" type="button" title="Zoom in">+</button>
        <button id="zoom-out" type="button" title="Zoom out">−</button>
        <button id="zoom-reset" type="button" title="Reset view">↺</button>
      </div>
      <div class="tooltip" id="map-tooltip"></div>
    </div>
    <div class="inspector" id="country-inspector" hidden></div>
    <div class="legend">
      <div class="legend-items">
        <span class="sw"><i style="background:#2d6a4f"></i> Strong (5–6/6)</span>
        <span class="sw"><i style="background:#529471"></i> Good (3.5–4.5/6)</span>
        <span class="sw"><i style="background:#c9963b"></i> Partial (2–3/6)</span>
        <span class="sw"><i style="background:#d97562"></i> Sparse / Missing</span>
        <span class="sw"><i style="background:#ece4d3"></i> Unmapped</span>
      </div>
      <span>Click any country to inspect datasets &amp; gaps</span>
    </div>
  </div>
</div>

<section class="sec">
  <div class="wrap">
    <div class="sec-head">
      <div>
        <span class="eyebrow">Explore &amp; Filter by Tag</span>
        <h2 id="dir-heading">Countries</h2>
      </div>
      <input class="search-input" id="dir-search" type="search" placeholder="Search country or language…">
    </div>
    <div class="filters-row">{domain_pills}</div>
    <div class="grid" id="dir-grid"></div>
  </div>
</section>

<section class="sec" style="padding-top:12px">
  <div class="wrap">
    <div class="gap-box" style="display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:16px">
      <div style="max-width:640px">
        <span class="eyebrow">Community Curation</span>
        <h2 style="margin:4px 0 6px">Help map the world’s open AI data</h2>
        <p class="card-meta" style="margin:0">Spot a missing flagship dataset, a mislabelled translation, or a sovereign data gap? Suggest it in 30 seconds via GitHub Issue or edit <code>data/curated/flagship.json</code> directly via Pull Request.</p>
      </div>
      <div style="display:flex;flex-wrap:wrap;gap:8px">
        <a class="btn" style="margin-top:0" href="{esc(issue_add_url())}" target="_blank" rel="noopener">+ Suggest a dataset ↗</a>
        <a class="btn-ghost" href="{esc(PR_EDIT_URL)}" target="_blank" rel="noopener">Edit flagship.json (PR) ↗</a>
        <a class="btn-ghost" href="{esc(CONTRIBUTING_URL)}" target="_blank" rel="noopener">Contribution guide ↗</a>
      </div>
    </div>
  </div>
</section>"""

    scripts = """<script src="/assets/vendor/d3.min.js"></script>
<script src="/assets/vendor/topojson-client.min.js"></script>
<script src="/app.js"></script>"""
    return page_shell("Open Data Atlas", "World map of open AI training datasets and sovereign data gaps by country, language, and post-training stage.", body, active="map", extra_scripts=scripts, page_url="/", og_image="home.jpg")


def main():
    # Write client atlas.json (includes top 3 datasets per stage + curated flagships & gaps for inline zoom inspector)
    curated_langs = CURATED.get("languages", {})
    atlas_client = {
        "crawl_date": MINED["crawl_date"],
        "taxonomy": TAXONOMY,
        "languages": {
            code: {
                "code": l["code"],
                "name": l["name"],
                "native_name": l["native_name"],
                "speakers_m": l["speakers_m"],
                "countries": l["countries"],
                "total_datasets": l["total_datasets"],
                "readiness": l["readiness"],
                "native_readiness": l["native_readiness"],
                "missing_stages": l["missing_stages"],
                "native_missing_stages": l["native_missing_stages"],
                "top_domains": l["top_domains"],
                "editorial_summary": curated_langs.get(code, {}).get("editorial_summary"),
                "gaps": curated_langs.get(code, {}).get("gaps", []),
                "flagship": curated_langs.get(code, {}).get("flagship", []),
                "stages": {
                    sid: {
                        "status": st["status"],
                        "native_status": st["native_status"],
                        "focused": st["focused"],
                        "permissive_focused": st["permissive_focused"],
                        "native_permissive": st["native_permissive"],
                        "datasets": [
                            {
                                "id": ds["id"],
                                "provenance": ds.get("provenance", "native"),
                                "rows": ds["rows"],
                                "downloads": ds["downloads"],
                                "likes": ds["likes"],
                                "license": ds["license"],
                                "license_class": ds["license_class"],
                                "lab_id": ds["lab_id"],
                                "lab_name": ds["lab_name"],
                                "domains": ds["domains"][:2],
                            }
                            for ds in st["datasets"][:3]
                        ],
                    }
                    for sid, st in l["stages"].items()
                },
            }
            for code, l in MINED["languages"].items()
        },
        "countries": MINED["countries"],
    }
    with open(os.path.join(ROOT, "data", "atlas.json"), "w", encoding="utf-8") as f:
        json.dump(atlas_client, f, ensure_ascii=False)

    # Index & Gaps
    with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
        f.write(build_index())
    os.makedirs(os.path.join(ROOT, "gaps"), exist_ok=True)
    with open(os.path.join(ROOT, "gaps", "index.html"), "w", encoding="utf-8") as f:
        f.write(build_gaps_page())

    # Language pages
    curated_langs = CURATED.get("languages", {})
    for code, lang in MINED["languages"].items():
        d = os.path.join(ROOT, "languages", code)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(build_language_page(lang, curated_langs))

    # Country pages
    for cid, country in MINED["countries"].items():
        d = os.path.join(ROOT, "countries", country["slug"])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(build_country_page(country, curated_langs))

    # Export datasets.csv (curated + top mined per language/stage)
    with open(os.path.join(ROOT, "datasets.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["language", "language_name", "stage", "dataset_id", "license", "license_class", "rows", "downloads", "likes", "domains", "lab_id"])
        for code, lang in sorted(MINED["languages"].items()):
            for s in STAGES:
                for ds in lang["stages"][s["id"]]["datasets"][:3]:
                    w.writerow([code, lang["name"], s["id"], ds["id"], ds["license"], ds["license_class"], ds["rows"], ds["downloads"], ds["likes"], ";".join(ds["domains"]), ds["lab_id"] or ""])

    # Export llms.txt & sitemap.xml
    urls = ["https://data.renaissancelabs.eu/", "https://data.renaissancelabs.eu/gaps/"]
    llms = ["# Open Data Atlas (data.renaissancelabs.eu)", "", "World map of open AI training datasets and missing data gaps by country, language, and training stage.", ""]
    for code, lang in sorted(MINED["languages"].items()):
        u = f"https://data.renaissancelabs.eu/languages/{code}/"
        urls.append(u)
        llms.append(f"- [{lang['name']}]({u}): readiness {lang['readiness']}/6, {lang['total_datasets']} datasets, missing: {', '.join(lang['missing_stages']) or 'none'}")
    for c in sorted(MINED["countries"].values(), key=lambda x: x["name"]):
        urls.append(f"https://data.renaissancelabs.eu/countries/{c['slug']}/")
    with open(os.path.join(ROOT, "llms.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(llms) + "\n")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u in urls:
            f.write(f"  <url><loc>{u}</loc></url>\n")
        f.write("</urlset>\n")

    print(f"Built Open Data Atlas: {len(MINED['countries'])} countries, {len(MINED['languages'])} languages")


if __name__ == "__main__":
    main()
