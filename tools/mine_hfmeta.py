#!/usr/bin/env python3
"""Mine local hfmeta.db + labs-map/labs.csv into data/mined.json for Open Data Atlas.

Produces per-language and per-country stage coverage, top high-quality datasets per stage,
extensible tag facets (domain, modality, license), and explicit missing-data gaps.
"""
import collections
import csv
import json
import os
import re
import sqlite3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HFMETA_DB = os.environ.get("HFMETA_DB", "/Users/birger/RenaissanceLabs/hfmeta/hfmeta.db")
LABS_CSV = "/Users/birger/RenaissanceLabs/labs-map/labs.csv"
COUNTRIES_TOPO = os.path.join(ROOT, "assets", "vendor", "countries-110m.json")
OUT_PATH = os.path.join(ROOT, "data", "mined.json")

# Language registry: code -> (name, native_name, speakers_millions, aliases, countries_iso_num)
# ISO numeric codes match world-atlas countries-110m.json (zero-padded 3-digit strings).
LANGUAGES = {
    "en": ("English", "English", 1500, ["en", "eng"], ["840", "826", "124", "036", "554", "372", "710", "566", "404", "288", "800", "356", "608"]),
    "zh": ("Chinese", "中文", 1300, ["zh", "zho", "cmn", "zh-cn", "zh-tw"], ["156", "158"]),
    "hi": ("Hindi", "हिन्दी", 609, ["hi", "hin"], ["356"]),
    "es": ("Spanish", "Español", 559, ["es", "spa"], ["724", "484", "170", "032", "604", "862", "152", "218", "320", "192", "068", "214", "340", "600", "222", "558", "188", "591", "858"]),
    "fr": ("French", "Français", 312, ["fr", "fra", "fre"], ["250", "056", "756", "124", "686", "384", "120", "180", "466", "562", "854", "204", "768", "450", "504", "788", "012"]),
    "ar": ("Arabic", "العربية", 330, ["ar", "ara", "arb", "arz", "ary"], ["818", "012", "729", "368", "504", "682", "887", "760", "788", "400", "784", "434", "422", "512", "414", "634", "478", "275"]),
    "bn": ("Bengali", "বাংলা", 278, ["bn", "ben"], ["050", "356"]),
    "pt": ("Portuguese", "Português", 264, ["pt", "por", "pt-br"], ["076", "620", "024", "508", "624"]),
    "ru": ("Russian", "Русский", 255, ["ru", "rus"], ["643", "112", "398", "417"]),
    "ur": ("Urdu", "اردو", 238, ["ur", "urd"], ["586", "356"]),
    "id": ("Indonesian", "Bahasa Indonesia", 199, ["id", "ind"], ["360"]),
    "de": ("German", "Deutsch", 134, ["de", "deu", "ger"], ["276", "040", "756", "442"]),
    "ja": ("Japanese", "日本語", 123, ["ja", "jpn"], ["392"]),
    "sw": ("Swahili", "Kiswahili", 100, ["sw", "swa", "swh"], ["834", "404", "800", "646", "180"]),
    "mr": ("Marathi", "मराठी", 99, ["mr", "mar"], ["356"]),
    "te": ("Telugu", "తెలుగు", 96, ["te", "tel"], ["356"]),
    "tr": ("Turkish", "Türkçe", 90, ["tr", "tur"], ["792", "196"]),
    "ta": ("Tamil", "தமிழ்", 86, ["ta", "tam"], ["356", "144"]),
    "vi": ("Vietnamese", "Tiếng Việt", 85, ["vi", "vie"], ["704"]),
    "ko": ("Korean", "한국어", 81, ["ko", "kor"], ["410", "408"]),
    "ha": ("Hausa", "Hausa", 80, ["ha", "hau"], ["566", "562"]),
    "fa": ("Persian", "فارسی", 78, ["fa", "fas", "per", "pes"], ["364", "004", "762"]),
    "it": ("Italian", "Italiano", 67, ["it", "ita"], ["380", "756"]),
    "th": ("Thai", "ไทย", 61, ["th", "tha"], ["764"]),
    "am": ("Amharic", "አማርኛ", 60, ["am", "amh"], ["231"]),
    "yo": ("Yoruba", "Yorùbá", 47, ["yo", "yor"], ["566", "204"]),
    "pl": ("Polish", "Polski", 41, ["pl", "pol"], ["616"]),
    "uk": ("Ukrainian", "Українська", 39, ["uk", "ukr"], ["804"]),
    "ml": ("Malayalam", "മലയാളം", 38, ["ml", "mal"], ["356"]),
    "om": ("Oromo", "Afaan Oromoo", 37, ["om", "orm"], ["231", "404"]),
    "my": ("Burmese", "မြန်မာဘာသာ", 33, ["my", "mya"], ["104"]),
    "ig": ("Igbo", "Igbo", 31, ["ig", "ibo"], ["566"]),
    "uz": ("Uzbek", "Oʻzbekcha", 34, ["uz", "uzb"], ["860"]),
    "ms": ("Malay", "Bahasa Melayu", 33, ["ms", "msa", "zsm"], ["458", "096"]),
    "tl": ("Tagalog / Filipino", "Filipino", 45, ["tl", "tgl", "fil"], ["608"]),
    "zu": ("Zulu", "isiZulu", 28, ["zu", "zul"], ["710"]),
    "nl": ("Dutch", "Nederlands", 25, ["nl", "nld", "dut"], ["528", "056", "740"]),
    "ro": ("Romanian", "Română", 24, ["ro", "ron", "rum"], ["642", "498"]),
    "so": ("Somali", "Soomaali", 24, ["so", "som"], ["706", "231", "262"]),
    "az": ("Azerbaijani", "Azərbaycanca", 23, ["az", "aze"], ["031"]),
    "ne": ("Nepali", "नेपाली", 20, ["ne", "nep"], ["524"]),
    "xh": ("Xhosa", "isiXhosa", 19, ["xh", "xho"], ["710"]),
    "km": ("Khmer", "ខ្មែរ", 18, ["km", "khm"], ["116"]),
    "af": ("Afrikaans", "Afrikaans", 18, ["af", "afr"], ["710", "516"]),
    "si": ("Sinhala", "සිංහල", 17, ["si", "sin"], ["144"]),
    "kk": ("Kazakh", "Қазақша", 16, ["kk", "kaz"], ["398"]),
    "rw": ("Kinyarwanda", "Ikinyarwanda", 15, ["rw", "kin"], ["646"]),
    "bm": ("Bambara", "Bamanankan", 14, ["bm", "bam"], ["466"]),
    "hu": ("Hungarian", "Magyar", 13, ["hu", "hun"], ["348"]),
    "el": ("Greek", "Ελληνικά", 13, ["el", "ell", "gre"], ["300", "196"]),
    "sv": ("Swedish", "Svenska", 13, ["sv", "swe"], ["752", "246"]),
    "wo": ("Wolof", "Wolof", 12, ["wo", "wol"], ["686", "270"]),
    "cs": ("Czech", "Čeština", 11, ["cs", "ces", "cze"], ["203"]),
    "lg": ("Luganda", "Luganda", 11, ["lg", "lug"], ["800"]),
    "tw": ("Twi / Akan", "Twi", 11, ["tw", "twi", "ak", "aka"], ["288"]),
    "ca": ("Catalan", "Català", 10, ["ca", "cat"], ["724"]),
    "he": ("Hebrew", "עברית", 9, ["he", "heb"], ["376"]),
    "ti": ("Tigrinya", "ትግርኛ", 9, ["ti", "tir"], ["232", "231"]),
    "sr": ("Serbian", "Српски", 9, ["sr", "srp"], ["688", "070", "499"]),
    "bg": ("Bulgarian", "Български", 8, ["bg", "bul"], ["100"]),
    "qu": ("Quechua", "Runasimi", 8, ["qu", "que"], ["604", "068", "218"]),
    "gn": ("Guaraní", "Avañe'ẽ", 7, ["gn", "grn"], ["600"]),
    "sq": ("Albanian", "Shqip", 7, ["sq", "sqi"], ["008"]),
    "da": ("Danish", "Dansk", 6, ["da", "dan"], ["208"]),
    "fi": ("Finnish", "Suomi", 6, ["fi", "fin"], ["246"]),
    "no": ("Norwegian", "Norsk", 5.5, ["no", "nor", "nb", "nob", "nn", "nno"], ["578"]),
    "sk": ("Slovak", "Slovenčina", 5.5, ["sk", "slk"], ["703"]),
    "hr": ("Croatian", "Hrvatski", 5.5, ["hr", "hrv"], ["191", "070"]),
    "mn": ("Mongolian", "Монгол", 5.5, ["mn", "mon"], ["496"]),
    "ka": ("Georgian", "ქართული", 4, ["ka", "kat"], ["268"]),
    "hy": ("Armenian", "Հայերեն", 4, ["hy", "hye"], ["051"]),
    "lt": ("Lithuanian", "Lietuvių", 3, ["lt", "lit"], ["440"]),
    "sl": ("Slovenian", "Slovenščina", 2.5, ["sl", "slv"], ["705"]),
    "gl": ("Galician", "Galego", 2.4, ["gl", "glg"], ["724"]),
    "lv": ("Latvian", "Latviešu", 1.8, ["lv", "lav"], ["428"]),
    "mk": ("Macedonian", "Македонски", 1.6, ["mk", "mkd"], ["807"]),
    "et": ("Estonian", "Eesti", 1.1, ["et", "est"], ["233"]),
    "eu": ("Basque", "Euskara", 0.8, ["eu", "eus"], ["724", "250"]),
    "cy": ("Welsh", "Cymraeg", 0.7, ["cy", "cym"], ["826"]),
    "is": ("Icelandic", "Íslenska", 0.4, ["is", "isl"], ["352"]),
    "ga": ("Irish", "Gaeilge", 0.3, ["ga", "gle"], ["372"]),
}

STAGE_SHAPES = {
    "pretraining": {"text"},
    "sft": {"chat", "instruction", "prompt_completion", "qa"},
    "preference": {"preference"},
    "reasoning": {"reasoning", "trajectory", "tool_use"},
    "speech": {"speech", "audio"},
    "eval": {"multiple_choice", "classification"},
}

DOMAIN_PATTERNS = {
    "legal": re.compile(r"\b(legal|law|court|statute|parliament|constitution|juridic|lag|domstol|caselaw|lexam)\b", re.I),
    "medical": re.compile(r"\b(medic|clinic|health|biomed|patient|hospital|pubmed|radiology)\b", re.I),
    "public-sector": re.compile(r"\b(gov|government|public[-_ ]sector|myndighet|municipality|parliament|civic|policy|riksdag|storting)\b", re.I),
    "code": re.compile(r"\b(code|coding|python|github|swe[-_ ]bench|programming|sql)\b", re.I),
    "math": re.compile(r"\b(math|gsm8k|algebra|calculus|theorem|lean4|olympiad|arithmetic)\b", re.I),
    "science": re.compile(r"\b(science|scientific|physics|chemistry|biology|arxiv|scholarly)\b", re.I),
    "finance": re.compile(r"\b(financ|bank|stock|economy|economic|trading|accounting)\b", re.I),
    "news": re.compile(r"\b(news|newspaper|journalism|article|press|broadcast|telegram-news)\b", re.I),
    "safety": re.compile(r"\b(safety|toxic|jailbreak|red[-_ ]team|guard|harmless|hate[-_ ]speech|bias)\b", re.I),
    "culture": re.compile(r"\b(culture|cultural|heritage|history|literature|folklore|wiki|idiom)\b", re.I),
}

TRANSLATED_PAT = re.compile(
    r"(translat|deepl|nllb|alpaca|dolly|ultrachat|ultrafeedback|orca|gsm8k|mmlu|hellaswag|"
    r"smoltalk|sharegpt|mmarco|squad|truthfulqa|winogrande|openassistant|oasst|hh-rlhf|mt-bench)",
    re.I,
)
SYNTHETIC_PAT = re.compile(
    r"(synth|synthetic|distill|magpie|evol[-_ ]instruct|cosmopedia|nemotron-personas|"
    r"generated|voxcpm|gpt-?4|claude|deepseek-r1|open-r1|r1-distill)",
    re.I,
)


def infer_provenance(ds_id, desc, langs):
    blob = f"{ds_id} {desc or ''}"
    # Non-English datasets matching English benchmark/SFT translation patterns are marked translated
    non_en = any(l != "en" for l in langs)
    if non_en and TRANSLATED_PAT.search(blob):
        return "translated"
    if SYNTHETIC_PAT.search(blob):
        return "synthetic"
    return "native"

# Build alias -> canonical language code
ALIAS_TO_LANG = {}
for code, (_, _, _, aliases, _) in LANGUAGES.items():
    for a in aliases:
        ALIAS_TO_LANG[a.lower()] = code


def load_labs():
    hf_to_lab = {}
    country_labs = collections.defaultdict(list)
    if not os.path.exists(LABS_CSV):
        return hf_to_lab, country_labs
    with open(LABS_CSV, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("huggingface"):
                org = r["huggingface"].rstrip("/").split("/")[-1].lower()
                hf_to_lab[org] = {"id": r["id"], "name": r["name"], "country": r["country"]}
            if r.get("country"):
                country_labs[r["country"]].append({"id": r["id"], "name": r["name"], "city": r.get("city", ""), "type": r.get("type", "")})
    return hf_to_lab, country_labs


def infer_stage(shapes, tasks, modalities, ds_id, desc):
    # Priority order: preference -> reasoning -> speech -> eval -> sft -> pretraining
    s = set(shapes)
    t = set(tasks)
    text = f"{ds_id} {desc or ''}".lower()
    if "preference" in s or any(k in text for k in ("dpo", "rlhf", "preference", "chosen_rejected", "reward-model")):
        return "preference"
    if s & {"reasoning", "trajectory", "tool_use"} or any(k in text for k in ("reasoning", "chain-of-thought", "cot-", "math-500", "agentic", "tool-use", "r1-")):
        return "reasoning"
    if (s & {"speech", "audio"}) or ("audio" in modalities) or ("automatic-speech-recognition" in t) or ("text-to-speech" in t):
        return "speech"
    if "multiple_choice" in s or "benchmark" in t or any(k in text for k in ("benchmark", "mmlu", "eval", "hellaswag", "arc-challenge", "leaderboard")):
        return "eval"
    if s & {"chat", "instruction", "prompt_completion", "qa"} or any(k in text for k in ("instruct", "sft", "chat", "alpaca", "dolly", "oasst", "smoltalk", "qa")):
        return "sft"
    if "text" in s or "text" in modalities or "text-generation" in t or "language-modeling" in t:
        return "pretraining"
    return None


def infer_domains(ds_id, desc):
    blob = f"{ds_id} {desc or ''}"
    return [dom for dom, pat in DOMAIN_PATTERNS.items() if pat.search(blob)]


def main():
    hf_to_lab, country_labs = load_labs()
    topo = json.load(open(COUNTRIES_TOPO, encoding="utf-8"))
    topo_countries = {}
    for g in topo["objects"]["countries"]["geometries"]:
        if "id" not in g:
            continue
        cid = str(g["id"]).zfill(3)
        topo_countries[cid] = g["properties"]["name"]

    con = sqlite3.connect(HFMETA_DB)
    con.row_factory = sqlite3.Row

    # Pull crawl date
    crawl_date = con.execute("SELECT MAX(substr(last_modified, 1, 10)) FROM datasets WHERE last_modified <= '2026-12-31'").fetchone()[0]

    # Collect language tags per rid for our known languages
    placeholders = ",".join("?" * len(ALIAS_TO_LANG))
    lang_rows = con.execute(
        f"SELECT rid, LOWER(value) AS v FROM tags WHERE kind='language' AND LOWER(value) IN ({placeholders})",
        list(ALIAS_TO_LANG.keys()),
    ).fetchall()

    rid_langs = collections.defaultdict(set)
    for r in lang_rows:
        rid_langs[r["rid"]].add(ALIAS_TO_LANG[r["v"]])

    print(f"Matched {len(rid_langs)} language-tagged datasets across {len(LANGUAGES)} languages")

    # Fetch metadata for candidate datasets (open, non-disabled, non-gated, with >=1 download or like or rows)
    rids = list(rid_langs.keys())
    ds_meta = {}
    CHUNK = 5000
    for i in range(0, len(rids), CHUNK):
        chunk = rids[i : i + CHUNK]
        ph = ",".join("?" * len(chunk))
        q = f"""
        SELECT rid, id, author, downloads, likes, license, license_class,
               COALESCE(viewer_rows, card_rows, 0) AS rows,
               size_category, gated, disabled, substr(last_modified,1,10) AS last_modified,
               substr(description, 1, 280) AS desc
        FROM datasets
        WHERE rid IN ({ph})
          AND COALESCE(disabled, 0) = 0
          AND (gated IS NULL OR gated IN ('', 'no', '0', 'false'))
          AND (COALESCE(downloads,0) >= 5 OR COALESCE(likes,0) >= 2 OR COALESCE(viewer_rows, card_rows, 0) >= 500)
        """
        for row in con.execute(q, chunk):
            ds_meta[row["rid"]] = dict(row)

    print(f"Kept {len(ds_meta)} open, non-trivial datasets")

    # Pull shape, task, modality tags for kept datasets
    kept_rids = list(ds_meta.keys())
    rid_shapes = collections.defaultdict(set)
    rid_tasks = collections.defaultdict(set)
    rid_mods = collections.defaultdict(set)
    for i in range(0, len(kept_rids), CHUNK):
        chunk = kept_rids[i : i + CHUNK]
        ph = ",".join("?" * len(chunk))
        for row in con.execute(
            f"SELECT rid, kind, value FROM tags WHERE rid IN ({ph}) AND kind IN ('shape','task','modality','benchmark')",
            chunk,
        ):
            k, v = row[1], row[2]
            if k == "shape":
                rid_shapes[row[0]].add(v)
            elif k in ("task", "benchmark"):
                rid_tasks[row[0]].add(v if k == "task" else "benchmark")
            elif k == "modality":
                rid_mods[row[0]].add(v)

    # Aggregate per language & stage
    lang_stage_counts = {c: collections.Counter() for c in LANGUAGES}
    lang_stage_focused = {c: collections.Counter() for c in LANGUAGES}
    lang_stage_permissive = {c: collections.Counter() for c in LANGUAGES}
    lang_stage_native_perm = {c: collections.Counter() for c in LANGUAGES}
    lang_stage_native_focused = {c: collections.Counter() for c in LANGUAGES}
    lang_domain_counts = {c: collections.Counter() for c in LANGUAGES}
    lang_top = {c: {st: [] for st in STAGE_SHAPES} for c in LANGUAGES}
    lang_total = collections.Counter()

    for rid, m in ds_meta.items():
        langs = rid_langs[rid]
        n_langs = len(langs)
        stage = infer_stage(rid_shapes[rid], rid_tasks[rid], rid_mods[rid], m["id"], m["desc"])
        if not stage:
            continue
        domains = infer_domains(m["id"], m["desc"])
        provenance = infer_provenance(m["id"], m["desc"], langs)
        is_perm = m["license_class"] in ("permissive", "sharealike")
        author_low = (m["author"] or "").lower()
        lab_ref = hf_to_lab.get(author_low)

        # Quality score: favors native > synthetic > translated, focused language, permissive license, known lab
        focus_mult = 2.0 if n_langs == 1 else (1.3 if n_langs <= 3 else (0.55 if n_langs <= 10 else 0.15))
        prov_mult = 1.6 if provenance == "native" else (0.95 if provenance == "synthetic" else 0.65)
        lic_mult = 1.5 if m["license_class"] == "permissive" else (1.2 if m["license_class"] == "sharealike" else 0.65)
        lab_mult = 1.45 if lab_ref else 1.0
        rows_bonus = min(300, (m["rows"] or 0) ** 0.35)
        raw_score = (m["likes"] * 35 + min(m["downloads"], 150000) * 0.25 + rows_bonus) * focus_mult * prov_mult * lic_mult * lab_mult

        entry = {
            "id": m["id"],
            "author": m["author"],
            "lab_id": lab_ref["id"] if lab_ref else None,
            "lab_name": lab_ref["name"] if lab_ref else None,
            "stage": stage,
            "provenance": provenance,
            "rows": m["rows"] or 0,
            "size_category": m["size_category"],
            "downloads": m["downloads"] or 0,
            "likes": m["likes"] or 0,
            "license": m["license"] or "unknown",
            "license_class": m["license_class"] or "none",
            "last_modified": m["last_modified"],
            "multilingual": n_langs > 3,
            "n_langs": n_langs,
            "domains": domains,
            "modalities": sorted(rid_mods[rid]),
            "score": round(raw_score, 1),
        }

        for lc in langs:
            lang_total[lc] += 1
            lang_stage_counts[lc][stage] += 1
            if n_langs <= 5:
                lang_stage_focused[lc][stage] += 1
                if is_perm:
                    lang_stage_permissive[lc][stage] += 1
                if provenance == "native":
                    lang_stage_native_focused[lc][stage] += 1
                    if is_perm:
                        lang_stage_native_perm[lc][stage] += 1
            for d in domains:
                lang_domain_counts[lc][d] += 1
            bucket = lang_top[lc][stage]
            if len(bucket) < 12 or raw_score > bucket[-1]["score"]:
                bucket.append(entry)
                bucket.sort(key=lambda x: x["score"], reverse=True)
                if len(bucket) > 12:
                    bucket.pop()

    # Build language records with stricter native-aware readiness & gaps
    languages_out = {}
    for code, (name, native, speakers, aliases, cids) in LANGUAGES.items():
        stage_status = {}
        missing_stages = []
        native_missing_stages = []
        covered_count = 0.0
        native_covered = 0.0
        for st in STAGE_SHAPES:
            total_st = lang_stage_counts[code][st]
            focused_st = lang_stage_focused[code][st]
            perm_focused = lang_stage_permissive[code][st]
            nat_focused = lang_stage_native_focused[code][st]
            nat_perm = lang_stage_native_perm[code][st]
            top_items = lang_top[code][st][:6]
            best_nat_rows = max((x["rows"] for x in top_items if x["n_langs"] <= 5 and x["provenance"] == "native"), default=0)
            best_nat_likes = max((x["likes"] for x in top_items if x["n_langs"] <= 5 and x["provenance"] == "native"), default=0)

            # Overall readiness: Strong requires native permissive depth; translated-only caps at Partial!
            if nat_perm >= 3 and (best_nat_rows >= 5000 or best_nat_likes >= 15):
                status = "strong"
                covered_count += 1.0
            elif nat_perm >= 1 or perm_focused >= 2 or focused_st >= 3:
                status = "partial"
                covered_count += 0.5
            else:
                status = "missing"
                missing_stages.append(st)

            # Strict native-only status
            if nat_perm >= 3 and (best_nat_rows >= 5000 or best_nat_likes >= 15):
                nat_status = "strong"
                native_covered += 1.0
            elif nat_perm >= 1 or nat_focused >= 2:
                nat_status = "partial"
                native_covered += 0.5
            else:
                nat_status = "missing"
                native_missing_stages.append(st)

            stage_status[st] = {
                "status": status,
                "native_status": nat_status,
                "total": total_st,
                "focused": focused_st,
                "permissive_focused": perm_focused,
                "native_permissive": nat_perm,
                "datasets": top_items,
            }

        languages_out[code] = {
            "code": code,
            "name": name,
            "native_name": native,
            "speakers_m": speakers,
            "countries": [cid for cid in cids if cid in topo_countries],
            "total_datasets": lang_total[code],
            "readiness": round(covered_count, 1),
            "native_readiness": round(native_covered, 1),
            "stages": stage_status,
            "missing_stages": missing_stages,
            "native_missing_stages": native_missing_stages,
            "top_domains": dict(lang_domain_counts[code].most_common(8)),
        }

    # Build country records by aggregating languages spoken in each country
    country_to_langs = collections.defaultdict(list)
    for code, info in languages_out.items():
        for cid in info["countries"]:
            country_to_langs[cid].append(code)

    # Normalize country name matching for labs.csv
    LAB_COUNTRY_ALIASES = {
        "United States of America": "United States",
        "Czechia": "Czechia",
        "South Korea": "South Korea",
        "Dem. Rep. Congo": "DR Congo",
    }

    countries_out = {}
    for cid, cname in sorted(topo_countries.items(), key=lambda x: x[1]):
        lcodes = country_to_langs.get(cid, [])
        # Sort languages in country: put non-English national/local languages first when present, unless Anglosphere
        anglosphere = {"840", "826", "124", "036", "554", "372"}
        if cid not in anglosphere and "en" in lcodes and len(lcodes) > 1:
            primary_langs = [c for c in lcodes if c != "en"]
        else:
            primary_langs = list(lcodes)

        # Country readiness (overall + strict native-only)
        stage_summary = {}
        native_stage_summary = {}
        missing = []
        native_missing = []
        score = 0.0
        nat_score = 0.0
        for st in STAGE_SHAPES:
            statuses = [languages_out[lc]["stages"][st]["status"] for lc in primary_langs]
            if "strong" in statuses:
                st_val = "strong"
                score += 1.0
            elif "partial" in statuses:
                st_val = "partial"
                score += 0.5
            else:
                st_val = "missing"
                missing.append(st)
            stage_summary[st] = st_val

            nstatuses = [languages_out[lc]["stages"][st]["native_status"] for lc in primary_langs]
            if "strong" in nstatuses:
                nst_val = "strong"
                nat_score += 1.0
            elif "partial" in nstatuses:
                nst_val = "partial"
                nat_score += 0.5
            else:
                nst_val = "missing"
                native_missing.append(st)
            native_stage_summary[st] = nst_val

        lab_key = LAB_COUNTRY_ALIASES.get(cname, cname)
        local_labs = country_labs.get(lab_key, [])

        countries_out[cid] = {
            "iso_num": cid,
            "name": cname,
            "slug": re.sub(r"[^a-z0-9]+", "-", cname.lower()).strip("-"),
            "languages": lcodes,
            "primary_languages": primary_langs,
            "readiness": round(score, 1),
            "native_readiness": round(nat_score, 1),
            "stages": stage_summary,
            "native_stages": native_stage_summary,
            "missing_stages": missing,
            "native_missing_stages": native_missing,
            "labs": local_labs[:12],
        }

    out = {
        "crawl_date": crawl_date,
        "total_hub_datasets": 1151565,
        "indexed_open_datasets": len(ds_meta),
        "languages": languages_out,
        "countries": countries_out,
    }
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"Wrote {OUT_PATH}: {len(languages_out)} languages, {len(countries_out)} countries")


if __name__ == "__main__":
    main()
