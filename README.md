# Open Data Atlas

A world map and directory of high-quality open AI training datasets—and what is missing—for every country and language, by [Renaissance Labs](https://renaissancelabs.eu). Modeled on [Open Labs Atlas](https://labs.renaissancelabs.eu).

## Architecture

- `data/taxonomy.json`: Extensible tag taxonomy with sensible training-pipeline defaults (`pretraining`, `sft`, `preference`, `reasoning`, `speech`, `eval`) plus domain, modality, and provenance tags.
- `data/curated/flagship.json`: Hand-curated flagship datasets and editorial missing-data gap notes.
- `tools/mine_hfmeta.py`: Queries the local 1.15M-dataset Hugging Face index (`hfmeta.db`) and cross-links authors to `labs-map/labs.csv`, generating `data/mined.json`.
- `tools/build.py`: Builds the static site (`index.html`, `countries/<slug>/`, `languages/<code>/`, `gaps/`, `data/atlas.json`, `datasets.csv`, `llms.txt`, `sitemap.xml`).

## Contributing

Missing a flagship dataset for your language, or spotted a provenance/licence error?

- **Quickest (no code):** [Suggest a dataset](https://github.com/RenaissanceLabs-EU/data-atlas/issues/new?template=add-dataset.yml) or [report a correction](https://github.com/RenaissanceLabs-EU/data-atlas/issues/new?template=update-or-fix.yml) via GitHub Issues.
- **Direct PR:** Edit [`data/curated/flagship.json`](data/curated/flagship.json) and open a pull request — see [CONTRIBUTING.md](CONTRIBUTING.md) for the schema and guidelines.

## Build & Preview

```bash
python3 tools/mine_hfmeta.py
python3 tools/build.py
python3 -m http.server 8845 --bind 127.0.0.1
```
