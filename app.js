(async function () {
  const stageEl = document.getElementById("map-stage");
  if (!stageEl) return;

  const [atlas, topo] = await Promise.all([
    fetch("/data/atlas.json").then((r) => r.json()),
    fetch("/assets/vendor/countries-110m.json").then((r) => r.json()),
  ]);

  const countriesGeo = topojson.feature(topo, topo.objects.countries).features;
  const STAGES = atlas.taxonomy.stages;

  // Region zoom presets: [centerLon, centerLat, scale]
  const REGIONS = {
    world: null,
    europe: [15, 54, 3.6],
    africa: [20, 2, 2.3],
    "south-america": [-60, -22, 2.6],
    "north-america": [-100, 44, 2.3],
    "middle-east": [44, 27, 4.2],
    asia: [98, 30, 2.2],
    oceania: [142, -24, 3.2],
  };

  let mode = "country"; // "country" | "language"
  let activeStage = "all";
  let activeLang = "sv";
  let activeDomain = "all";
  let activeQuality = "all";
  let activeRegion = "world";
  let nativeOnly = false;
  let selectedCid = null;
  let searchTerm = "";

  function syncUrl() {
    const params = new URLSearchParams();
    if (selectedCid && atlas.countries[selectedCid]) {
      params.set("country", atlas.countries[selectedCid].slug);
    } else if (activeRegion && activeRegion !== "world") {
      params.set("region", activeRegion);
    }
    if (mode === "language") {
      params.set("mode", "language");
      params.set("lang", activeLang);
    }
    if (activeStage && activeStage !== "all") params.set("stage", activeStage);
    if (activeDomain && activeDomain !== "all") params.set("tag", activeDomain);
    if (activeQuality && activeQuality !== "all") params.set("quality", activeQuality);
    if (nativeOnly) params.set("native", "1");
    const qs = params.toString();
    const next = qs ? `${window.location.pathname}?${qs}` : window.location.pathname;
    history.replaceState(null, "", next);
  }

  const btnCountry = document.getElementById("mode-country");
  const btnLang = document.getElementById("mode-language");
  const btnNative = document.getElementById("native-toggle");
  const langPicker = document.getElementById("lang-picker");
  const langSelect = document.getElementById("lang-select");
  const langLink = document.getElementById("lang-page-link");
  const stageButtons = document.querySelectorAll("[data-stage]");
  const domainButtons = document.querySelectorAll("[data-domain]");
  const qualityButtons = document.querySelectorAll("[data-quality]");
  const regionButtons = document.querySelectorAll("[data-region]");
  const searchInput = document.getElementById("dir-search");
  const dirGrid = document.getElementById("dir-grid");
  const dirHeading = document.getElementById("dir-heading");
  const tooltip = document.getElementById("map-tooltip");
  const inspector = document.getElementById("country-inspector");

  const sortedLangs = Object.values(atlas.languages).sort((a, b) => b.speakers_m - a.speakers_m);
  sortedLangs.forEach((l) => {
    const opt = document.createElement("option");
    opt.value = l.code;
    opt.textContent = `${l.name} (${l.native_name}) · ${l.readiness}/6`;
    if (l.code === activeLang) opt.selected = true;
    langSelect.appendChild(opt);
  });

  // D3 SVG + Zoom setup
  const width = 960;
  const height = 470;
  const svg = d3.select(stageEl).append("svg").attr("viewBox", `0 0 ${width} ${height}`);
  const projection = d3.geoNaturalEarth1().fitExtent([[12, 12], [width - 12, height - 12]], { type: "Sphere" });
  const path = d3.geoPath(projection);

  const g = svg.append("g");
  g.append("path")
    .datum({ type: "Sphere" })
    .attr("d", path)
    .attr("fill", "#f3ece0")
    .attr("stroke", "#e3dac8");

  const paths = g.append("g")
    .selectAll("path")
    .data(countriesGeo)
    .join("path")
    .attr("class", "country-path")
    .attr("d", path);

  const zoom = d3.zoom()
    .scaleExtent([1, 10])
    .translateExtent([[0, 0], [width, height]])
    .filter((event) => {
      if (event.type === "wheel") return event.ctrlKey || event.metaKey;
      return !event.button;
    })
    .on("zoom", (event) => {
      g.attr("transform", event.transform);
    });

  svg.call(zoom);

  function resetZoom() {
    selectedCid = null;
    activeRegion = "world";
    paths.classed("selected", false);
    inspector.hidden = true;
    regionButtons.forEach((b) => b.classList.toggle("active", b.dataset.region === "world"));
    svg.transition().duration(600).call(zoom.transform, d3.zoomIdentity);
    syncUrl();
  }

  function zoomToRegion(key) {
    activeRegion = key;
    selectedCid = null;
    paths.classed("selected", false);
    inspector.hidden = true;
    regionButtons.forEach((b) => b.classList.toggle("active", b.dataset.region === key));
    const preset = REGIONS[key];
    if (!preset) {
      svg.transition().duration(600).call(zoom.transform, d3.zoomIdentity);
      syncUrl();
      return;
    }
    const [lon, lat, k] = preset;
    const [x, y] = projection([lon, lat]);
    const t = d3.zoomIdentity.translate(width / 2 - k * x, height / 2 - k * y).scale(k);
    svg.transition().duration(650).call(zoom.transform, t);
    syncUrl();
  }

  function zoomToFeature(feature) {
    const [[x0, y0], [x1, y1]] = path.bounds(feature);
    const dx = Math.max(20, x1 - x0);
    const dy = Math.max(20, y1 - y0);
    const x = (x0 + x1) / 2;
    const y = (y0 + y1) / 2;
    const k = Math.max(2.2, Math.min(7.5, 0.72 / Math.max(dx / width, dy / height)));
    const t = d3.zoomIdentity.translate(width / 2 - k * x, height / 2 - k * y).scale(k);
    svg.transition().duration(650).call(zoom.transform, t);
  }

  document.getElementById("zoom-in").addEventListener("click", () => {
    svg.transition().duration(260).call(zoom.scaleBy, 1.5);
  });
  document.getElementById("zoom-out").addEventListener("click", () => {
    svg.transition().duration(260).call(zoom.scaleBy, 1 / 1.5);
  });
  document.getElementById("zoom-reset").addEventListener("click", resetZoom);

  regionButtons.forEach((b) => {
    b.addEventListener("click", () => {
      if (b.dataset.region === "world") {
        resetZoom();
      } else {
        zoomToRegion(b.dataset.region);
      }
    });
  });

  function colorForScore(score) {
    if (score >= 5) return "#2d6a4f";
    if (score >= 3.5) return "#529471";
    if (score >= 2) return "#c9963b";
    if (score >= 0.5) return "#d9825b";
    return "#d8c8b6";
  }

  function colorForStatus(st) {
    if (st === "strong") return "#2d6a4f";
    if (st === "partial") return "#c9963b";
    return "#d97562";
  }

  function fmtNum(n) {
    n = Number(n || 0);
    if (n >= 1e6) return (n / 1e6).toFixed(1) + "M";
    if (n >= 1e3) return (n / 1e3).toFixed(1) + "k";
    return String(n);
  }

  function badgeClass(score) {
    if (score >= 4.5) return "score-high";
    if (score >= 2.5) return "score-mid";
    return "score-low";
  }

  function renderCountryInspector(cid, fallbackName) {
    const c = cid ? atlas.countries[cid] : null;
    if (!c) {
      inspector.hidden = true;
      return;
    }
    const plangs = c.primary_languages.map((lc) => atlas.languages[lc]).filter(Boolean);
    const allLangs = c.languages.map((lc) => atlas.languages[lc]).filter(Boolean);

    const langChips = allLangs.map(
      (l) => `<a class="lab-chip" href="/languages/${l.code}/"><b>${l.name}</b> (${l.readiness}/6)</a>`
    ).join("");

    const labChips = (c.labs || []).slice(0, 6).map(
      (lb) => `<a class="lab-chip" href="https://labs.renaissancelabs.eu/labs/${lb.id}/" target="_blank" rel="noopener">${lb.name} ↗</a>`
    ).join("");

    // Gaps summary
    const gaps = [];
    plangs.forEach((l) => (l.gaps || []).forEach((g) => gaps.push(`[${l.name}] ${g}`)));
    (c.missing_stages || []).forEach((ms) => {
      const st = STAGES.find((s) => s.id === ms);
      if (st) gaps.push(`No dedicated open ${st.label} datasets across primary local languages.`);
    });

    const gapHtml = gaps.length
      ? `<div class="gap-box" style="margin:12px 0">
          <h2 style="font-size:17px;margin-bottom:4px">What’s missing in ${c.name}</h2>
          <ul>${gaps.slice(0, 4).map((g) => `<li>${g}</li>`).join("")}</ul>
        </div>`
      : "";

    // 6-stage dataset cards
    const stageCards = STAGES.map((s) => {
      const stVal = c.stages[s.id] || "missing";
      const seen = new Set();
      const items = [];
      plangs.forEach((l) => {
        (l.flagship || []).forEach((f) => {
          if (f.stage === s.id && !seen.has(f.id)) {
            seen.add(f.id);
            items.push({
              id: f.id,
              url: f.url || `https://huggingface.co/datasets/${f.id}`,
              note: f.note || f.provenance || "Curated flagship",
              flagship: true,
              qscore: f.quality_score,
              qgrade: f.quality_grade,
              auditSlug: f.audit_slug,
            });
          }
        });
      });
      plangs.forEach((l) => {
        const stObj = l.stages[s.id];
        if (!stObj) return;
        (stObj.datasets || []).forEach((ds) => {
          if (!seen.has(ds.id) && items.length < 3) {
            seen.add(ds.id);
            const parts = [];
            if (ds.license && ds.license !== "unknown") parts.push(ds.license);
            if (ds.rows) parts.push(`${fmtNum(ds.rows)} rows`);
            if (ds.downloads) parts.push(`${fmtNum(ds.downloads)} dl/mo`);
            items.push({ id: ds.id, url: `https://huggingface.co/datasets/${ds.id}`, note: parts.join(" · "), flagship: false });
          }
        });
      });

      const dsHtml = items.length
        ? items.map((d) => {
            const qBadge = d.qscore != null
              ? `<a class="q-badge ${d.qscore >= 90 ? "q-a" : d.qscore >= 80 ? "q-b" : d.qscore >= 70 ? "q-c" : "q-d"}" href="/audits/${d.auditSlug}/" style="margin-left:6px;text-decoration:none;font-size:10.5px">${d.qscore}/100 · ${d.qgrade} →</a>`
              : "";
            return `<div class="insp-ds">
              <a href="${d.url}" target="_blank" rel="noopener">${d.id}</a>
              ${d.flagship ? '<span class="tag t-flag" style="margin-left:6px">Flagship</span>' : ""}${qBadge}
              <small>${d.note}</small>
            </div>`;
          }).join("")
        : `<p class="card-meta" style="font-size:12.5px">No focused open datasets indexed yet.</p>`;

      return `<div class="insp-stage">
        <div class="insp-stage-head">
          <b>${s.label}</b>
          <span class="sdot s-${stVal}">${stVal}</span>
        </div>
        ${dsHtml}
      </div>`;
    }).join("");

    inspector.innerHTML = `
      <div class="insp-head">
        <div>
          <span class="eyebrow">Zoomed Country View · ${c.readiness} / 6 readiness</span>
          <h2>${c.name || fallbackName}</h2>
          <div class="labs-row" style="margin-top:8px">${langChips || '<span class="card-meta">No mapped primary languages yet</span>'}</div>
          ${labChips ? `<div class="labs-row" style="margin-top:6px">${labChips}</div>` : ""}
        </div>
        <div class="insp-actions">
          <button class="btn-ghost" id="insp-copy" type="button">Copy link</button>
          <a class="btn-ghost" href="https://github.com/RenaissanceLabs-EU/data-atlas/issues/new?template=add-dataset.yml&language=${encodeURIComponent(c.name || fallbackName)}&title=${encodeURIComponent('[Dataset] ' + (c.name || fallbackName) + ': ')}" target="_blank" rel="noopener">+ Suggest dataset ↗</a>
          <a class="btn" style="margin-top:0" href="/countries/${c.slug}/">Open full country page →</a>
          <button class="btn-ghost" id="insp-close" type="button">Reset zoom ✕</button>
        </div>
      </div>
      ${gapHtml}
      <div class="insp-grid">${stageCards}</div>
    `;
    inspector.hidden = false;
    document.getElementById("insp-close").addEventListener("click", resetZoom);
    const copyBtn = document.getElementById("insp-copy");
    if (copyBtn) {
      copyBtn.addEventListener("click", async () => {
        const shareUrl = window.location.href;
        try {
          await navigator.clipboard.writeText(shareUrl);
          copyBtn.textContent = "Copied ✓";
          setTimeout(() => { copyBtn.textContent = "Copy link"; }, 1800);
        } catch {
          window.prompt("Copy link:", shareUrl);
        }
      });
    }
  }

  function getLangScore(l) {
    return nativeOnly ? (l.native_readiness ?? l.readiness) : l.readiness;
  }
  function getLangStageStatus(l, sid) {
    const st = l.stages[sid];
    return nativeOnly ? (st.native_status || st.status) : st.status;
  }
  function getCountryScore(c) {
    return nativeOnly ? (c.native_readiness ?? c.readiness) : c.readiness;
  }
  function getCountryStageStatus(c, sid) {
    return nativeOnly ? (c.native_stages?.[sid] || c.stages[sid]) : c.stages[sid];
  }

  function updateMap() {
    if (mode === "language") {
      const lang = atlas.languages[activeLang];
      const cset = new Set(lang ? lang.countries : []);
      langLink.href = `/languages/${activeLang}/`;
      langLink.textContent = `Open ${lang.name} page →`;

      paths.attr("fill", (d) => {
        const cid = d.id != null ? String(d.id).padStart(3, "0") : null;
        if (!cid || !cset.has(cid)) return "#ece4d3";
        if (activeStage === "all") return colorForScore(getLangScore(lang));
        return colorForStatus(getLangStageStatus(lang, activeStage));
      });
    } else {
      paths.attr("fill", (d) => {
        const cid = d.id != null ? String(d.id).padStart(3, "0") : null;
        const c = cid ? atlas.countries[cid] : null;
        if (!c || !c.primary_languages.length) return "#ece4d3";
        if (activeStage === "all") return colorForScore(getCountryScore(c));
        return colorForStatus(getCountryStageStatus(c, activeStage));
      });
    }
  }

  paths
    .on("mousemove", (event, d) => {
      const cid = d.id != null ? String(d.id).padStart(3, "0") : null;
      const c = cid ? atlas.countries[cid] : null;
      const rect = stageEl.getBoundingClientRect();
      let html = `<b>${d.properties.name}</b>`;
      if (mode === "language") {
        const lang = atlas.languages[activeLang];
        const spoken = cid && lang.countries.includes(cid);
        if (spoken) {
          html += `${lang.name}: <b>${lang.readiness}/6</b> readiness`;
          if (lang.missing_stages.length) {
            html += `<div class="tt-miss">Missing: ${lang.missing_stages.join(", ")}</div>`;
          }
        } else {
          html += `Click to zoom &amp; inspect ${d.properties.name}`;
        }
      } else if (c && c.primary_languages.length) {
        const lnames = c.primary_languages.map((lc) => atlas.languages[lc]?.name || lc).join(", ");
        html += `Readiness: ${c.readiness}/6 · ${lnames}`;
        if (activeStage !== "all") {
          html += `<br>Stage (${activeStage}): <b>${c.stages[activeStage]}</b>`;
        }
        if (c.missing_stages.length) {
          html += `<div class="tt-miss">Missing: ${c.missing_stages.join(", ")}</div>`;
        }
      } else {
        html += `No indexed native language data yet`;
      }
      tooltip.innerHTML = html;
      tooltip.classList.add("show");
      const x = Math.min(event.clientX - rect.left + 14, rect.width - 290);
      const y = Math.max(8, event.clientY - rect.top - 10);
      tooltip.style.left = `${x}px`;
      tooltip.style.top = `${y}px`;
    })
    .on("mouseleave", () => tooltip.classList.remove("show"))
    .on("click", (_, d) => {
      const cid = d.id != null ? String(d.id).padStart(3, "0") : null;
      selectedCid = cid;
      activeRegion = "world";
      paths.classed("selected", (p) => p === d);
      zoomToFeature(d);
      renderCountryInspector(cid, d.properties.name);
      syncUrl();
    });

  function countryQualityStats(c) {
    let count = 0, sum = 0;
    (c.primary_languages || []).forEach((lc) => {
      const l = atlas.languages[lc];
      if (l && l.audited_count && l.avg_quality != null) {
        count += l.audited_count;
        sum += l.avg_quality * l.audited_count;
      }
    });
    return { count, avg: count ? Math.round(sum / count) : null };
  }

  function passesQualityFilter(count, avg) {
    if (activeQuality === "all") return true;
    if (activeQuality === "reviewed") return count > 0;
    if (activeQuality === "q85") return count > 0 && avg != null && avg >= 85;
    if (activeQuality === "q75") return count > 0 && avg != null && avg >= 75;
    return true;
  }

  function renderDirectory() {
    const q = searchTerm.trim().toLowerCase();
    if (mode === "language") {
      dirHeading.textContent = "Languages";
      let items = sortedLangs.filter((l) => {
        if (q && !`${l.name} ${l.native_name} ${l.code}`.toLowerCase().includes(q)) return false;
        if (activeDomain !== "all" && !(l.top_domains && l.top_domains[activeDomain])) return false;
        if (!passesQualityFilter(l.audited_count || 0, l.avg_quality)) return false;
        return true;
      });
      if (activeQuality !== "all") {
        items.sort((a, b) => (b.avg_quality || 0) - (a.avg_quality || 0) || (b.audited_count || 0) - (a.audited_count || 0));
      } else if (activeStage !== "all") {
        const order = { strong: 0, partial: 1, missing: 2 };
        items.sort((a, b) => order[a.stages[activeStage].status] - order[b.stages[activeStage].status] || b.speakers_m - a.speakers_m);
      }
      dirGrid.innerHTML = items.map((l) => {
        const dots = STAGES.map((s) => `<span class="sdot s-${l.stages[s.id].status}">${s.short}</span>`).join("");
        const qPill = l.audited_count
          ? `<span class="q-badge ${l.avg_quality >= 90 ? "q-a" : l.avg_quality >= 80 ? "q-b" : "q-c"}" style="margin-top:8px">★ ${l.audited_count} reviewed · avg ${l.avg_quality}/100</span>`
          : "";
        return `<a class="card" href="/languages/${l.code}/">
          <div class="card-top">
            <h3>${l.name}</h3>
            <span class="score-badge ${badgeClass(l.readiness)}">${l.readiness} / 6</span>
          </div>
          <div class="card-meta">${l.native_name} · ~${l.speakers_m}M speakers · ${l.total_datasets.toLocaleString()} HF datasets</div>
          ${qPill}
          <div class="stage-dots">${dots}</div>
        </a>`;
      }).join("");
    } else {
      dirHeading.textContent = "Countries";
      let items = Object.values(atlas.countries).filter((c) => {
        if (!c.primary_languages.length) return false;
        const lnames = c.primary_languages.map((lc) => atlas.languages[lc]?.name || lc).join(" ");
        if (q && !`${c.name} ${lnames}`.toLowerCase().includes(q)) return false;
        if (activeDomain !== "all") {
          const hasDom = c.primary_languages.some((lc) => atlas.languages[lc]?.top_domains?.[activeDomain]);
          if (!hasDom) return false;
        }
        const qs = countryQualityStats(c);
        if (!passesQualityFilter(qs.count, qs.avg)) return false;
        return true;
      });
      if (activeQuality !== "all") {
        items.sort((a, b) => (countryQualityStats(b).avg || 0) - (countryQualityStats(a).avg || 0) || b.readiness - a.readiness);
      } else {
        items.sort((a, b) => b.readiness - a.readiness || b.labs.length - a.labs.length || a.name.localeCompare(b.name));
      }
      dirGrid.innerHTML = items.slice(0, 60).map((c) => {
        const lnames = c.primary_languages.map((lc) => atlas.languages[lc]?.name || lc).slice(0, 3).join(", ");
        const dots = STAGES.map((s) => `<span class="sdot s-${c.stages[s.id]}">${s.short}</span>`).join("");
        const labNote = c.labs.length ? ` · ${c.labs.length} Atlas lab${c.labs.length > 1 ? "s" : ""}` : "";
        const qs = countryQualityStats(c);
        const qPill = qs.count
          ? `<span class="q-badge ${qs.avg >= 90 ? "q-a" : qs.avg >= 80 ? "q-b" : "q-c"}" style="margin-top:8px">★ ${qs.count} reviewed · avg ${qs.avg}/100</span>`
          : "";
        return `<a class="card" href="/countries/${c.slug}/">
          <div class="card-top">
            <h3>${c.name}</h3>
            <span class="score-badge ${badgeClass(c.readiness)}">${c.readiness} / 6</span>
          </div>
          <div class="card-meta">${lnames}${labNote}</div>
          ${qPill}
          <div class="stage-dots">${dots}</div>
        </a>`;
      }).join("");
    }
  }

  btnCountry.addEventListener("click", () => {
    mode = "country";
    btnCountry.classList.add("active");
    btnLang.classList.remove("active");
    langPicker.hidden = true;
    updateMap();
    renderDirectory();
    syncUrl();
  });

  btnLang.addEventListener("click", () => {
    mode = "language";
    btnLang.classList.add("active");
    btnCountry.classList.remove("active");
    langPicker.hidden = false;
    updateMap();
    renderDirectory();
    syncUrl();
  });

  if (btnNative) {
    btnNative.addEventListener("click", () => {
      nativeOnly = !nativeOnly;
      btnNative.classList.toggle("active", nativeOnly);
      updateMap();
      renderDirectory();
      if (selectedCid) renderCountryInspector(selectedCid, "");
      syncUrl();
    });
  }

  langSelect.addEventListener("change", () => {
    activeLang = langSelect.value;
    updateMap();
    syncUrl();
  });

  stageButtons.forEach((b) => {
    b.addEventListener("click", () => {
      activeStage = b.dataset.stage;
      stageButtons.forEach((x) => x.classList.toggle("active", x === b));
      updateMap();
      renderDirectory();
      syncUrl();
    });
  });

  domainButtons.forEach((b) => {
    b.addEventListener("click", () => {
      activeDomain = b.dataset.domain;
      domainButtons.forEach((x) => x.classList.toggle("active", x === b));
      renderDirectory();
      syncUrl();
    });
  });

  qualityButtons.forEach((b) => {
    b.addEventListener("click", () => {
      activeQuality = b.dataset.quality;
      qualityButtons.forEach((x) => x.classList.toggle("active", x === b));
      renderDirectory();
      syncUrl();
    });
  });

  searchInput.addEventListener("input", () => {
    searchTerm = searchInput.value;
    renderDirectory();
  });

  // Restore state from URL query params (e.g. ?country=sweden&stage=reasoning&native=1)
  function applyInitialParams() {
    const params = new URLSearchParams(window.location.search);
    const pStage = params.get("stage");
    if (pStage && (pStage === "all" || STAGES.some((s) => s.id === pStage))) {
      activeStage = pStage;
      stageButtons.forEach((x) => x.classList.toggle("active", x.dataset.stage === activeStage));
    }
    const pTag = params.get("tag");
    if (pTag) {
      activeDomain = pTag;
      domainButtons.forEach((x) => x.classList.toggle("active", x.dataset.domain === activeDomain));
    }
    const pQual = params.get("quality");
    if (pQual) {
      activeQuality = pQual;
      qualityButtons.forEach((x) => x.classList.toggle("active", x.dataset.quality === activeQuality));
    }
    if (params.get("native") === "1") {
      nativeOnly = true;
      if (btnNative) btnNative.classList.add("active");
    }
    const pLang = params.get("lang");
    if (pLang && atlas.languages[pLang]) {
      activeLang = pLang;
      langSelect.value = pLang;
    }
    if (params.get("mode") === "language" || (pLang && !params.get("country"))) {
      mode = "language";
      btnLang.classList.add("active");
      btnCountry.classList.remove("active");
      langPicker.hidden = false;
    }

    updateMap();
    renderDirectory();

    const pCountry = params.get("country");
    const pRegion = params.get("region");
    if (pCountry) {
      const match = Object.values(atlas.countries).find((c) => c.slug === pCountry.toLowerCase());
      if (match) {
        const feat = countriesGeo.find((f) => f.id != null && String(f.id).padStart(3, "0") === match.iso_num);
        selectedCid = match.iso_num;
        if (feat) {
          paths.classed("selected", (p) => p === feat);
          zoomToFeature(feat);
        }
        renderCountryInspector(match.iso_num, match.name);
      }
    } else if (pRegion && REGIONS[pRegion]) {
      zoomToRegion(pRegion);
    }
  }

  applyInitialParams();
})();
