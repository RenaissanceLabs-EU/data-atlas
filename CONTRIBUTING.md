# Contributing to Open Data Atlas

Open Data Atlas tracks high-quality open AI datasets and sovereign data gaps across 81 languages and 174 countries at **[data.renaissancelabs.eu](https://data.renaissancelabs.eu/)**.

Community contributions are warmly welcome — whether you want to add a flagship dataset for your language, flag a translated dataset mislabelled as native, or document an important data gap.

---

## Option 1: Suggest a dataset or fix via GitHub Issue (30 seconds, no code)

- **[Suggest a dataset](https://github.com/RenaissanceLabs-EU/data-atlas/issues/new?template=add-dataset.yml)** — fill in the dataset ID/URL, language, training stage, provenance, and licence.
- **[Report a correction or update](https://github.com/RenaissanceLabs-EU/data-atlas/issues/new?template=update-or-fix.yml)** — fix a provenance tag, licence, country-language mapping, or gap note.

Every country page, language page, and missing training stage on [data.renaissancelabs.eu](https://data.renaissancelabs.eu/) also has pre-filled **Suggest a dataset** and **Suggest an edit** buttons.

---

## Option 2: Submit a Pull Request (direct edit)

Curated flagship datasets, editorial summaries, and gap notes live in a single JSON file:

```
data/curated/flagship.json
```

### 1. Add your dataset entry

Find (or add) the ISO 639-1 language key (e.g. `"sv"`, `"it"`, `"ja"`) in `data/curated/flagship.json` and append an entry to `"flagship"`:

```json
{
  "id": "org/dataset-name",
  "url": "https://github.com/org/repo",
  "stage": "reasoning",
  "provenance": "native-curated",
  "license": "apache-2.0",
  "license_class": "permissive",
  "domains": ["public-sector", "code"],
  "note": "One-sentence summary of what the dataset contains, its size, and why it matters."
}
```

Field reference:
- **`id`** *(required)*: Hugging Face dataset ID (`org/name`) or GitHub `owner/repo`.
- **`url`** *(optional)*: Include if the dataset is hosted outside Hugging Face (otherwise defaults to `https://huggingface.co/datasets/<id>`).
- **`stage`** *(required)*: One of `pretraining`, `sft`, `preference`, `reasoning`, `eval`, `speech`.
- **`provenance`** *(required)*: One of `native-human`, `native-curated`, `synthetic`, `translated`.
- **`license`** *(required)*: SPDX identifier such as `mit`, `apache-2.0`, `cc-by-4.0`, `cc0-1.0`, `cc-by-sa-4.0`.
- **`license_class`** *(required)*: `permissive`, `sharealike`, `noncommercial`, or `other`.
- **`domains`** *(optional)*: Array of tags (`medical`, `legal`, `public-sector`, `code`, `math`, `science`, `culture`, `education`, `news`, `office`).
- **`note`** *(required)*: Concise, factual 1-sentence description.

### 2. Rebuild the static site (optional)

```bash
python3 tools/build.py
```

(If you edit `data/curated/flagship.json` directly in the GitHub web UI, you can skip the build step and a maintainer will rebuild on merge.)

### 3. Open a Pull Request

Describe what you added and link to the dataset card or paper if helpful.

---

## Curation principles

1. **Open & non-gated:** Datasets should be publicly downloadable without manual gatekeeper approval.
2. **Honest provenance:** Translated datasets are useful, but native human-written and native-curated data are tracked separately so sovereign readiness scores stay accurate.
3. **Clear licensing:** Permissive licences (`CC0`, `CC-BY`, `MIT`, `Apache-2.0`) are prioritized for sovereign model training.
