## What does this PR add or update?

<!-- Briefly describe the datasets, language notes, or fixes included in this PR. -->

## Checklist

- [ ] Datasets added to `data/curated/flagship.json` are publicly accessible (not gated) with verified URLs / Hugging Face IDs
- [ ] `stage` is one of `pretraining`, `sft`, `preference`, `reasoning`, `eval`, `speech`
- [ ] `provenance` accurately distinguishes `native-human`, `native-curated`, `synthetic`, or `translated`
- [ ] `license` and `license_class` (`permissive`, `sharealike`, `noncommercial`, `other`) are verified
- [ ] Ran `python3 tools/build.py` (optional — maintainers can also rebuild on merge)
