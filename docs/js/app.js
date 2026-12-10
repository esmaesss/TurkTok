/* Morfoskop: sayfa mantığı (canlı tokenizasyon + rapor + altın küme). */
(function () {
  "use strict";

  const S = window.TurkTokSegment;
  const TRANSFORMERS_URL = "https://cdn.jsdelivr.net/npm/@huggingface/transformers@4.3.2/dist/transformers.min.js";

  // Tarayıcıda çalışabilen tokenizer'lar (tokenizer.json'u olanlar).
  // BERTurk'ün tokenizer.json dosyası olmadığı için yalnızca raporda yer alıyor.
  const LIVE = [
    { key: "gpt2", label: "GPT-2", repo: "Xenova/gpt2", family: "bytelevel", on: true },
    { key: "cl100k", label: "GPT-4 (cl100k)", repo: "Xenova/gpt-4", family: "bytelevel", on: true },
    { key: "o200k", label: "GPT-4o (o200k)", repo: "Xenova/gpt-4o", family: "bytelevel", on: true },
    { key: "qwen25", label: "Qwen2.5", repo: "Qwen/Qwen2.5-7B", family: "bytelevel", on: false },
    { key: "cosmos_gpt2", label: "Cosmos GPT-2 (TR)", repo: "ytu-ce-cosmos/turkish-gpt2", family: "bytelevel", on: true },
    { key: "turna", label: "TURNA", repo: "boun-tabi-LMG/TURNA", family: "sentencepiece", on: true },
  ];

  const $ = (id) => document.getElementById(id);
  const el = (tag, attrs = {}, ...children) => {
    const n = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (k === "class") n.className = v;
      else if (k === "text") n.textContent = v;
      else n.setAttribute(k, v);
    }
    for (const c of children) if (c != null) n.append(c);
    return n;
  };
  const fmt = (x, d = 2) => (Number.isFinite(x) ? x.toFixed(d) : "–");
  const pct = (x, d = 1) => (Number.isFinite(x) ? (100 * x).toFixed(d) + "%" : "–");

  // ------------------------------------------------------------ chips
  function chipFromPiece(piece) {
    const chip = el("span", { class: "chip" + (piece.partial ? " partial" : "") });
    if (piece.partial) chip.title = "Bu token bir harfin yalnızca bir kısmını (byte) taşıyor.";
    for (const part of piece.parts) {
      if (part.hex) {
        chip.append(el("span", { class: "hex", text: part.text }));
        continue;
      }
      // Boşluk ve satır sonlarını görünür yap
      const segs = part.text.split(/( |\n|\t)/);
      for (const s of segs) {
        if (s === "") continue;
        if (s === " ") chip.append(el("span", { class: "sp", text: "␣" }));
        else if (s === "\n") chip.append(el("span", { class: "sp", text: "↵" }));
        else if (s === "\t") chip.append(el("span", { class: "sp", text: "⇥" }));
        else chip.append(document.createTextNode(s));
      }
    }
    return chip;
  }

  // ------------------------------------------------------- live section
  let libPromise = null;
  function loadLib() {
    if (!libPromise) {
      libPromise = import(TRANSFORMERS_URL).then((m) => {
        m.env.allowLocalModels = false;
        // file:// ile açıldığında tarayıcı önbelleği (Cache API) kullanılamayabilir
        if (location.protocol === "file:") m.env.useBrowserCache = false;
        return m;
      });
      libPromise.catch(() => { libPromise = null; });
    }
    return libPromise;
  }

  const tokCache = new Map();
  function getTokenizer(spec) {
    if (!tokCache.has(spec.key)) {
      const p = loadLib().then((m) => m.AutoTokenizer.from_pretrained(spec.repo));
      p.catch(() => tokCache.delete(spec.key));
      tokCache.set(spec.key, p);
    }
    return tokCache.get(spec.key);
  }

  function renderControls() {
    const box = $("tok-controls");
    for (const spec of LIVE) {
      const cb = el("input", { type: "checkbox", id: "cb-" + spec.key });
      cb.checked = spec.on;
      box.append(el("label", { for: "cb-" + spec.key }, cb, spec.label));
    }
  }

  function tokenizeWith(tok, spec, text) {
    const ids = tok.encode(text, { add_special_tokens: false });
    let pieces;
    const tokens = tok.tokenize(text);
    if (tokens.length === ids.length) {
      pieces = S.piecesFromTokens(tokens, spec.family);
    } else {
      // Güvenli geri dönüş: her ID'yi ayrı çöz
      pieces = ids.map((id) => {
        const t = tok.decode([id], { skip_special_tokens: false, clean_up_tokenization_spaces: false });
        return { parts: [{ text: t, hex: false }], partial: t.includes("�") };
      });
    }
    return { ids, pieces };
  }

  async function runLive() {
    const text = $("input").value;
    const chosen = LIVE.filter((s) => $("cb-" + s.key).checked);
    const out = $("results");
    out.replaceChildren();
    if (!text.trim()) { $("run-status").textContent = "Önce bir metin yazın."; return; }
    if (!chosen.length) { $("run-status").textContent = "En az bir tokenizer seçin."; return; }
    const words = S.countWords(text);
    $("run").disabled = true;
    $("run-status").textContent = "Tokenizer'lar yükleniyor…";

    const jobs = chosen.map(async (spec) => {
      const card = el("div", { class: "card" });
      const head = el("div", { class: "result-head" }, el("h3", { text: spec.label }));
      const stats = el("div", { class: "stats", text: "yükleniyor…" });
      head.append(stats);
      card.append(head);
      out.append(card);
      try {
        const tok = await getTokenizer(spec);
        const { ids, pieces } = tokenizeWith(tok, spec, text);
        const partial = pieces.filter((p) => p.partial).length;
        stats.replaceChildren(
          el("span", {}, el("b", { text: String(ids.length) }), " token"),
          el("span", {}, el("b", { text: words ? fmt(ids.length / words) : "–" }), " token/kelime"),
          el("span", {}, el("b", { text: String(partial) }), " yarım harfli token"),
        );
        const chips = el("div", { class: "chips" });
        pieces.forEach((p) => chips.append(chipFromPiece(p)));
        card.append(chips);
      } catch (e) {
        stats.replaceChildren(el("span", { class: "error", text: "Yüklenemedi: " + (e && e.message ? e.message : e) }));
      }
    });
    await Promise.all(jobs);
    $("run").disabled = false;
    $("run-status").textContent = `${words} kelime`;
  }

  // ----------------------------------------------------------- report
  const METRICS = [
    { key: "fertility", title: "Token/kelime", hint: "Düşük daha iyi", f: (x) => fmt(x), lowerBetter: true },
    { key: "single_token_words", title: "Tek token'a sığan kelime", hint: "Yüksek daha iyi", f: (x) => pct(x) },
    { key: "split_char_words", title: "Harfi bölünen kelime", hint: "Düşük daha iyi", f: (x) => pct(x), lowerBetter: true },
    { key: "boundary_precision", title: "Morfem sınırı kesinliği", hint: "Token sınırlarının ne kadarı gerçek ek sınırı", f: (x) => fmt(x, 3) },
    { key: "boundary_recall", title: "Morfem sınırı duyarlılığı", hint: "Gerçek ek sınırlarının ne kadarı yakalandı", f: (x) => fmt(x, 3) },
    { key: "boundary_f1", title: "Morfem sınırı F1", hint: "Kesinlik ve duyarlılığın dengesi", f: (x) => fmt(x, 3) },
  ];

  const tooltip = () => $("tooltip");
  function showTip(evt, html) {
    const t = tooltip();
    t.replaceChildren(...html);
    t.style.display = "block";
    const pad = 14;
    let x = evt.clientX + pad, y = evt.clientY + pad;
    const r = t.getBoundingClientRect();
    if (x + r.width > window.innerWidth - 8) x = evt.clientX - r.width - pad;
    if (y + r.height > window.innerHeight - 8) y = evt.clientY - r.height - pad;
    t.style.left = x + "px";
    t.style.top = y + "px";
  }
  const hideTip = () => { tooltip().style.display = "none"; };

  function renderReport(R) {
    const rows = R.tokenizers;
    $("report-meta").textContent =
      `Korpus: ${R.corpus.file} (${R.corpus.lines} paragraf, ${R.corpus.words} kelime) · ` +
      `Altın küme: ${R.gold.length} kelime · Üretildi: ${R.generated_at.replace("T", " ")}. ` +
      `Örnek korpus küçüktür; büyük bir korpusla tekrar çalıştırmak için README'ye bakın.`;

    const charts = $("charts");
    for (const m of METRICS) {
      const max = Math.max(...rows.map((r) => r[m.key]), 1e-9);
      const card = el("div", { class: "card chart" }, el("h3", { text: m.title }), el("div", { class: "hint", text: m.hint }));
      for (const r of rows) {
        const v = r[m.key];
        const bar = el("div", { class: "bar" });
        bar.style.width = `calc(${(100 * v) / max}% - 56px)`;
        const row = el("div", { class: "bar-row" },
          el("div", { class: "name", text: r.label }),
          el("div", { class: "bar-track" }, bar, el("span", { class: "bar-val", text: m.f(v) })));
        row.addEventListener("mousemove", (e) => showTip(e, [
          el("b", { text: r.label }), el("br"),
          document.createTextNode(`${m.title}: ${m.f(v)}`), el("br"),
          el("span", { class: "muted", text: `${r.algorithm} · sözlük ${r.vocab_size.toLocaleString("tr-TR")}` }),
        ]));
        row.addEventListener("mouseleave", hideTip);
        card.append(row);
      }
      charts.append(card);
    }

    const cols = [
      ["label", "Tokenizer", (x) => x], ["algorithm", "Algoritma", (x) => x],
      ["vocab_size", "Sözlük", (x) => x.toLocaleString("tr-TR")],
      ["fertility", "Token/kelime ↓", (x) => fmt(x)], ["chars_per_token", "Karakter/token ↑", (x) => fmt(x)],
      ["single_token_words", "Tek token ↑", (x) => pct(x)], ["split_char_words", "Harfi bölünen ↓", (x) => pct(x)],
      ["boundary_precision", "Kesinlik", (x) => fmt(x, 3)], ["boundary_recall", "Duyarlılık", (x) => fmt(x, 3)],
      ["boundary_f1", "F1", (x) => fmt(x, 3)], ["exact_match", "Tam eşleşme", (x) => pct(x)],
      ["roundtrip", "Kayıpsız dönüş", (x) => pct(x, 0)],
    ];
    const table = el("table");
    table.append(el("thead", {}, el("tr", {}, ...cols.map((c) => el("th", { scope: "col", text: c[1] })))));
    const tb = el("tbody");
    for (const r of rows) tb.append(el("tr", {}, ...cols.map((c) => el("td", { text: c[2](r[c[0]]) }))));
    table.append(tb);
    $("table").append(table);

    if (R.skipped && R.skipped.length) {
      $("skipped").textContent = "Atlananlar: " + R.skipped.map((s) => `${s.label} (${s.reason})`).join("; ");
    }
  }

  // -------------------------------------------------------------- gold
  function renderGold(R) {
    const sel = $("gold-select");
    R.gold.forEach((g, i) => sel.append(el("option", { value: String(i), text: g.word })));
    const show = () => {
      const g = R.gold[Number(sel.value)];
      const view = $("gold-view");
      view.replaceChildren();
      const goldChips = el("div", { class: "chips" });
      g.morphs.forEach((m) => goldChips.append(chipFromPiece({ parts: [{ text: m, hex: false }], partial: false })));
      view.append(el("div", { class: "gold-row" }, el("b", { text: "Doğru bölünme" }), goldChips, el("span")));
      for (const r of R.tokenizers) {
        const ex = R.examples[r.key] && R.examples[r.key][g.word];
        if (!ex) continue;
        const chips = el("div", { class: "chips" });
        ex.pieces.forEach((p) => chips.append(chipFromPiece({ parts: [{ text: p.t, hex: false }], partial: p.partial })));
        const badge = ex.exact
          ? el("span", { class: "badge ok", text: "✓ tam eşleşme" })
          : el("span", { class: "badge", text: `D ${ex.tp} · Y ${ex.fp} · K ${ex.fn}` });
        view.append(el("div", { class: "gold-row" }, el("span", { class: "muted", text: r.label }), chips, badge));
      }
    };
    sel.addEventListener("change", show);
    $("gold-random").addEventListener("click", () => {
      sel.value = String(Math.floor(Math.random() * R.gold.length));
      show();
    });
    const start = R.gold.findIndex((g) => g.word === "evlerimizden");
    sel.value = String(start >= 0 ? start : 0);
    show();
  }

  // -------------------------------------------------------------- init
  renderControls();
  $("run").addEventListener("click", runLive);
  $("input").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) runLive();
  });

  const R = window.TURKTOK_REPORT;
  if (R && Array.isArray(R.tokenizers) && R.tokenizers.length) {
    renderReport(R);
    renderGold(R);
  } else {
    $("report-meta").textContent = "Rapor verisi bulunamadı. Repo kökünde `python -m turktok.baseline` çalıştırın.";
    $("gold-view").textContent = "Rapor verisi yok.";
  }
})();
