# Open Data Atlas

A world map and directory of high-quality open AI training datasets—and what is missing—for every country and language, by [Renaissance Labs](https://renaissancelabs.eu). Modeled on [Open Labs Atlas](https://labs.renaissancelabs.eu).

## Architecture

- `data/taxonomy.json`: Extensible tag taxonomy with sensible training-pipeline defaults (`pretraining`, `sft`, `preference`, `reasoning`, `speech`, `eval`) plus domain, modality, and provenance tags.
- `data/curated/flagship.json`: Hand-curated flagship datasets and editorial missing-data gap notes.
- `tools/mine_hfmeta.py`: Queries the local 1.15M-dataset Hugging Face index (`hfmeta.db`) and cross-links authors to `labs-map/labs.csv`, generating `data/mined.json`.
- `tools/build.py`: Builds the static site (`index.html`, `countries/<slug>/`, `languages/<code>/`, `gaps/`, `data/atlas.json`, `datasets.csv`, `llms.txt`, `sitemap.xml`).

## Build & Preview

```bash
python3 tools/mine_hfmeta.py
python3 tools/build.py
python3 -m http.server 8845 --bind 127.0.0.1
```
