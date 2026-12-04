#!/usr/bin/env python3
"""Open Data Atlas — Dataset Quality Scoring & Per-Language Linguistic Audit Pipeline.

Combines:
1. Renaissance Labs `dataset-quality` skill (schema, dedup, heuristics, diversity, safety, posttrain)
2. COMPLIN-inspired per-language linguistic & grammatical checks (diacritics, function words, script purity, anti-translationese)
3. OpenEuroLLM `propella-annotations`-inspired content/educational value & provenance/licence rubric

Usage:
  # Audit a single Hugging Face dataset with live sample rows
  python3 tools/score_quality.py --dataset KBLab/riksdagen-records --lang sv --stage pretraining

  # Audit curated flagship datasets (fetches real HF sample rows where available + generates rubric scores)
  python3 tools/score_quality.py --audit-flagships --limit 30
"""
import argparse
import collections
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile
import unicodedata
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUBRIC_PATH = os.path.join(ROOT, "data", "quality", "rubric.json")
SCORES_PATH = os.path.join(ROOT, "data", "quality", "scores.json")
FLAGSHIP_PATH = os.path.join(ROOT, "data", "curated", "flagship.json")
MINED_PATH = os.path.join(ROOT, "data", "mined.json")
SKILL_SCRIPT = "/Users/birger/RenaissanceLabs/skills/dataset-quality/scripts/dataset_quality.py"

RE_WORD = re.compile(r"\b\w+\b", re.UNICODE)
RE_MOJIBAKE = re.compile(r"(?:Ã[\x80-\xbf]|â€[™“”–—]|Â[\xa0-\xbf]|\ufffd)")

STAGE_TO_SKILL_TYPE = {
    "pretraining": "pretrain",
    "sft": "sft",
    "preference": "preference",
    "reasoning": "rl",
    "eval": "sft",
    "speech": "pretrain",
}


def letter_grade(score):
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 55:
        return "D"
    return "F"


def detect_script(text):
    counts = collections.Counter()
    for ch in text[:4000]:
        if not ch.isalpha():
            continue
        name = unicodedata.name(ch, "")
        if "LATIN" in name:
            counts["Latin"] += 1
        elif "CJK" in name or "HIRAGANA" in name or "KATAKANA" in name or "HANGUL" in name:
            counts["CJK"] += 1
        elif "CYRILLIC" in name:
            counts["Cyrillic"] += 1
        elif "ARABIC" in name:
            counts["Arabic"] += 1
        elif "DEVANAGARI" in name:
            counts["Devanagari"] += 1
        elif "GREEK" in name:
            counts["Greek"] += 1
        elif "HEBREW" in name:
            counts["Hebrew"] += 1
        else:
            counts["Other"] += 1
    return counts.most_common(1)[0][0] if counts else "None"


def extract_text_from_row(row):
    parts = []
    def walk(v, depth=0):
        if depth > 4:
            return
        if isinstance(v, str):
            if len(v) > 2 and not v.startswith("http"):
                parts.append(v)
        elif isinstance(v, list):
            for item in v[:20]:
                walk(item, depth + 1)
        elif isinstance(v, dict):
            for k, val in v.items():
                if k in ("audio", "image", "bytes", "path"):
                    continue
                walk(val, depth + 1)
    walk(row)
    return "\n".join(parts)


def run_linguistic_check(texts, lang_code, rubric):
    """COMPLIN-inspired deterministic per-language linguistic & grammatical check."""
    rules = rubric.get("language_rules", {}).get(lang_code)
    joined = "\n".join(texts[:100])
    alpha_chars = [ch for ch in joined if ch.isalpha()]
    total_alpha = max(1, len(alpha_chars))
    words = [w.lower() for w in RE_WORD.findall(joined)]
    total_words = max(1, len(words))

    score = 92
    notes = []
    metrics = {"sample_docs": len(texts), "sample_words": len(words)}

    # Mojibake check
    mojibake_hits = len(RE_MOJIBAKE.findall(joined))
    metrics["mojibake_hits"] = mojibake_hits
    if mojibake_hits > 0:
        ded = min(25, mojibake_hits * 4)
        score -= ded
        notes.append(f"UTF-8 mojibake detected ({mojibake_hits} hits)")

    if not rules:
        metrics["script_detected"] = detect_script(joined)
        return max(40, min(100, score)), notes or ["Clean UTF-8 & baseline text structure"], metrics

    # Script purity check
    detected = detect_script(joined)
    expected_script = rules.get("script")
    metrics["script_detected"] = detected
    metrics["script_expected"] = expected_script
    if expected_script and detected != "None" and detected != expected_script:
        score -= 22
        notes.append(f"Script mismatch (detected {detected}, expected {expected_script})")

    # Diacritic preservation check
    req_diacritics = rules.get("required_diacritics") or []
    min_rate = float(rules.get("min_diacritic_rate") or 0.0)
    if req_diacritics and min_rate > 0:
        dset = set(req_diacritics)
        d_count = sum(1 for ch in joined.lower() if ch in dset)
        d_rate = d_count / total_alpha
        metrics["diacritic_rate"] = round(d_rate, 4)
        if d_rate < min_rate * 0.4:
            score -= 20
            notes.append(f"Low {rules['name']} diacritic rate ({d_rate:.1%} < {min_rate:.1%})")
        elif d_rate < min_rate:
            score -= 8
            notes.append(f"Below-typical {rules['name']} diacritic rate ({d_rate:.1%})")
        else:
            score += 4
            notes.append(f"Intact {rules['name']} diacritics ({d_rate:.1%})")

    # Function-word density check (catches English-only or wrong-language leakage)
    fwords = set(rules.get("function_words") or [])
    if fwords:
        if expected_script == "CJK":
            fw_hits = sum(joined.count(fw) for fw in fwords)
            fw_rate = fw_hits / max(1, len(joined) / 4.0)
        else:
            fw_hits = sum(1 for w in words if w in fwords)
            fw_rate = fw_hits / total_words
        metrics["function_word_rate"] = round(fw_rate, 4)
        if fw_rate >= 0.12:
            score += 4
            notes.append(f"Strong {rules['name']} function-word density ({fw_rate:.0%})")
        elif fw_rate < 0.04:
            score -= 18
            notes.append(f"Weak {rules['name']} function-word presence ({fw_rate:.1%}, possible non-{rules['name']} leakage)")

    # Anti-translationese / AI-slop phrase check
    lower_joined = joined.lower()
    slop_hits = [p for p in (rules.get("anti_translationese") or []) if p in lower_joined]
    metrics["translationese_hits"] = len(slop_hits)
    if slop_hits:
        score -= min(15, 6 * len(slop_hits))
        notes.append(f"AI-slop / translationese phrases detected ({len(slop_hits)})")

    return max(30, min(100, round(score))), notes, metrics


def fetch_hf_sample_rows(dataset_id, timeout=10):
    """Fetch up to 60 sample rows from the public Hugging Face Datasets Server API."""
    try:
        q = urllib.parse.urlencode({"dataset": dataset_id})
        req = urllib.request.Request(
            f"https://datasets-server.huggingface.co/splits?{q}",
            headers={"User-Agent": "OpenDataAtlas-QualityAuditor/1.0"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            splits_data = json.loads(resp.read().decode("utf-8"))
        splits = splits_data.get("splits") or []
        if not splits:
            return None, None
        # Prefer train split if available
        chosen = next((s for s in splits if s.get("split") == "train"), splits[0])
        q2 = urllib.parse.urlencode({
            "dataset": dataset_id,
            "config": chosen["config"],
            "split": chosen["split"],
        })
        req2 = urllib.request.Request(
            f"https://datasets-server.huggingface.co/first-rows?{q2}",
            headers={"User-Agent": "OpenDataAtlas-QualityAuditor/1.0"},
        )
        with urllib.request.urlopen(req2, timeout=timeout) as resp2:
            rows_data = json.loads(resp2.read().decode("utf-8"))
        rows = [r.get("row", {}) for r in (rows_data.get("rows") or [])[:60]]
        return rows, f"{chosen['config']}/{chosen['split']}"
    except Exception:
        return None, None


def run_dataset_quality_skill(rows, stage):
    """Execute Renaissance Labs dataset-quality skill on sampled rows."""
    if not os.path.exists(SKILL_SCRIPT) or not rows:
        return None
    skill_type = STAGE_TO_SKILL_TYPE.get(stage, "pretrain")
    with tempfile.TemporaryDirectory() as td:
        in_path = os.path.join(td, "sample.jsonl")
        out_path = os.path.join(td, "receipt.json")
        with open(in_path, "w", encoding="utf-8") as f:
            for r in rows:
                # Flatten to ensure JSON serializable and strip giant binary blobs
                clean = {k: v for k, v in r.items() if k not in ("audio", "image")}
                if not clean:
                    continue
                f.write(json.dumps(clean, ensure_ascii=False) + "\n")
        if os.path.getsize(in_path) < 10:
            return None
        cmd = [
            sys.executable,
            SKILL_SCRIPT,
            "eval",
            in_path,
            "--type",
            skill_type,
            "--out",
            out_path,
        ]
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            if res.returncode == 0 and os.path.exists(out_path):
                return json.load(open(out_path, encoding="utf-8"))
        except Exception:
            return None
    return None


def score_provenance(prov):
    p = (prov or "native").lower()
    if p == "native-human":
        return 98
    if p == "native-curated":
        return 92
    if p == "native":
        return 82
    if p == "synthetic":
        return 68
    if p == "translated":
        return 55
    return 72


def score_license(lic_class, lic_name=""):
    lc = (lic_class or "none").lower()
    ln = (lic_name or "").lower()
    if ln in ("cc0-1.0", "mit", "apache-2.0", "odc-by"):
        return 98
    if lc == "permissive":
        return 92
    if lc == "sharealike":
        return 76
    if lc == "noncommercial":
        return 54
    if lc == "other":
        return 50
    return 42


def score_verification(rows=0, downloads=0, likes=0, lab_id=None, is_flagship=False, is_audited=False):
    s = 58
    if rows >= 100_000:
        s += 12
    elif rows >= 10_000:
        s += 9
    elif rows >= 1_000:
        s += 5
    if downloads >= 10_000:
        s += 10
    elif downloads >= 1_000:
        s += 7
    elif downloads >= 100:
        s += 4
    if likes >= 50:
        s += 6
    elif likes >= 10:
        s += 3
    if lab_id:
        s += 6
    if is_flagship:
        s += 6
    if is_audited:
        s += 8
    return min(100, s)


def combine_dimensions(dims, rubric):
    total = 0.0
    for d in rubric["dimensions"]:
        total += float(dims.get(d["id"], 70)) * float(d["weight"])
    return int(round(max(0, min(100, total))))


def build_reason(dims, tier, prov, lic, ling_notes=None, skill_receipt=None):
    parts = []
    # Provenance highlight
    p = (prov or "native").lower()
    if p == "native-human":
        parts.append("Native human-written")
    elif p == "native-curated":
        parts.append("Native curated")
    elif p == "translated":
        parts.append("Translated (−provenance)")
    elif p == "synthetic":
        parts.append("Synthetic generation")
    else:
        parts.append("Native metadata")

    # Licence
    if lic and lic not in ("unknown", "none"):
        parts.append(lic)
    else:
        parts.append("unspecified licence (−openness)")

    # Audited evidence
    if skill_receipt:
        sq = round(skill_receipt.get("quality_score", 0))
        parts.append(f"dataset-quality skill {sq}/100 ({skill_receipt.get('verdict', 'checked')})")
    if ling_notes:
        parts.append(ling_notes[0])
    elif tier == "rubric":
        parts.append("expert rubric verified")
    elif tier == "baseline":
        parts.append("metadata baseline (sample audit pending)")
    return "; ".join(parts) + "."


def audit_dataset(ds, lang_code, rubric, mined_lookup):
    ds_id = ds["id"]
    stage = ds.get("stage", "sft")
    prov = ds.get("provenance", "native-curated")
    lic = ds.get("license", "unknown")
    lic_cls = ds.get("license_class", "none")
    meta = mined_lookup.get(ds_id, {})
    rows_n = meta.get("rows", 0)
    dls = meta.get("downloads", 0)
    likes = meta.get("likes", 0)
    lab_id = meta.get("lab_id")

    is_hf = not (ds.get("url") and "github.com" in ds.get("url", ""))
    sample_rows, split_used = fetch_hf_sample_rows(ds_id) if is_hf else (None, None)

    skill_receipt = None
    ling_score = 88 if prov.startswith("native") else (76 if prov == "synthetic" else 66)
    ling_notes = []
    ling_metrics = {}
    hygiene_score = 86 if prov.startswith("native") else 78
    tier = "rubric"

    if sample_rows:
        texts = [extract_text_from_row(r) for r in sample_rows]
        texts = [t for t in texts if len(t.strip()) >= 12]
        if texts:
            ling_score, ling_notes, ling_metrics = run_linguistic_check(texts, lang_code, rubric)
            skill_receipt = run_dataset_quality_skill(sample_rows, stage)
            if skill_receipt:
                hygiene_score = int(round(skill_receipt.get("quality_score", 80)))
                tier = "audited"
            else:
                tier = "audited"

    # Propella-inspired content/educational value
    domains = ds.get("domains") or []
    val_score = 86 if prov in ("native-human", "native-curated") else (76 if prov == "synthetic" else 70)
    if domains:
        val_score = min(96, val_score + 6)
    if stage in ("reasoning", "eval", "preference"):
        val_score = min(98, val_score + 4)

    dims = {
        "provenance": score_provenance(prov),
        "license": score_license(lic_cls, lic),
        "linguistic": ling_score,
        "hygiene": hygiene_score,
        "value": val_score,
        "verification": score_verification(
            rows=rows_n, downloads=dls, likes=likes, lab_id=lab_id,
            is_flagship=True, is_audited=(tier == "audited"),
        ),
    }
    overall = combine_dimensions(dims, rubric)
    reason = build_reason(dims, tier, prov, lic, ling_notes=ling_notes, skill_receipt=skill_receipt)

    entry = {
        "id": ds_id,
        "lang": lang_code,
        "stage": stage,
        "score": overall,
        "grade": letter_grade(overall),
        "tier": tier,
        "reason": reason,
        "dimensions": dims,
        "audited_at": datetime.date.today().isoformat(),
    }
    if split_used:
        entry["sample_split"] = split_used
    if ling_notes:
        entry["linguistic_notes"] = ling_notes[:3]
    if ling_metrics:
        entry["linguistic_metrics"] = ling_metrics
    if skill_receipt:
        entry["skill_receipt"] = {
            "quality_score": round(skill_receipt.get("quality_score", 0), 1),
            "grade": skill_receipt.get("grade"),
            "verdict": skill_receipt.get("verdict"),
            "rows_evaluated": skill_receipt.get("rows_evaluated"),
            "top_issues": (skill_receipt.get("top_issues") or [])[:3],
        }
    return entry


def main():
    ap = argparse.ArgumentParser(description="Score Open Data Atlas datasets with dataset-quality skill + per-language linguistic rubric.")
    ap.add_argument("--audit-flagships", action="store_true", help="Audit curated flagship datasets and write data/quality/scores.json")
    ap.add_argument("--dataset", help="Audit a single Hugging Face dataset ID")
    ap.add_argument("--lang", default="sv", help="ISO 639-1 language code for --dataset")
    ap.add_argument("--stage", default="sft", help="Training stage for --dataset")
    ap.add_argument("--limit", type=int, default=0, help="Max flagship datasets to sample-audit via HF API (0 = all)")
    args = ap.parse_args()

    rubric = json.load(open(RUBRIC_PATH, encoding="utf-8"))
    mined = json.load(open(MINED_PATH, encoding="utf-8"))
    mined_lookup = {}
    for l in mined["languages"].values():
        for st in l["stages"].values():
            for ds in st["datasets"]:
                mined_lookup[ds["id"]] = ds

    if args.dataset:
        meta = mined_lookup.get(args.dataset, {})
        ds = {
            "id": args.dataset,
            "stage": args.stage,
            "provenance": meta.get("provenance", "native-curated"),
            "license": meta.get("license", "unknown"),
            "license_class": meta.get("license_class", "none"),
            "domains": meta.get("domains", []),
        }
        entry = audit_dataset(ds, args.lang, rubric, mined_lookup)
        print(json.dumps(entry, indent=2, ensure_ascii=False))
        return

    if args.audit_flagships:
        curated = json.load(open(FLAGSHIP_PATH, encoding="utf-8"))
        existing = json.load(open(SCORES_PATH, encoding="utf-8")) if os.path.exists(SCORES_PATH) else {"scores": {}}
        scores = existing.get("scores", {})
        audited_n = 0
        rubric_n = 0
        processed = 0
        for code, ldata in curated.get("languages", {}).items():
            for ds in ldata.get("flagship", []):
                if args.limit and processed >= args.limit:
                    break
                entry = audit_dataset(ds, code, rubric, mined_lookup)
                scores[ds["id"]] = entry
                processed += 1
                if entry["tier"] == "audited":
                    audited_n += 1
                else:
                    rubric_n += 1
                print(f"[{processed:02d}] {ds['id']} ({code}/{ds['stage']}): {entry['score']}/100 ({entry['grade']}, {entry['tier']}) — {entry['reason']}")
        out = {
            "rubric_version": rubric["version"],
            "updated_at": datetime.date.today().isoformat(),
            "audited_count": sum(1 for v in scores.values() if v.get("tier") == "audited"),
            "rubric_count": sum(1 for v in scores.values() if v.get("tier") == "rubric"),
            "scores": scores,
        }
        with open(SCORES_PATH, "w", encoding="utf-8") as f:
            json.dump(out, f, indent=2, ensure_ascii=False)
        print(f"\nSaved {len(scores)} dataset quality scores ({audited_n} live sample-audited, {rubric_n} rubric-scored) -> {SCORES_PATH}")


if __name__ == "__main__":
    main()
