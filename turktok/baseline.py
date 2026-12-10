"""Aşama 0: hazır tokenizer'ların Türkçe üzerindeki taban ölçümü.

Kullanım (repo kök dizininde):
    python -m turktok.baseline
    python -m turktok.baseline --text benim_korpusum.txt --only gpt2,o200k,turna
    HF_TOKEN=hf_xxx python -m turktok.baseline --include-gated

Çıktılar:
    results/baseline.json   -> tüm sayılar
    results/baseline.md     -> okunabilir tablo
    docs/data/report.js     -> web sayfasının (docs/index.html) okuduğu veri
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .metrics import boundary_metrics, corpus_metrics, iter_words, load_gold
from .tokenizers import TOKENIZERS, load_tokenizer

ROOT = Path(__file__).resolve().parent.parent


def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Türkçe tokenizer taban ölçümü")
    p.add_argument("--text", default=str(ROOT / "data" / "sample_tr.txt"),
                   help="Düz metin korpusu (UTF-8, her satır bir paragraf)")
    p.add_argument("--gold", default=str(ROOT / "data" / "gold_segmentations.tsv"),
                   help="Altın morfem segmentasyonları (TSV)")
    p.add_argument("--only", default="", help="Virgülle ayrılmış tokenizer anahtarları")
    p.add_argument("--include-gated", action="store_true",
                   help="Erişim izni gereken modelleri de dene (HF_TOKEN gerekir)")
    p.add_argument("--out", default=str(ROOT / "results"), help="Çıktı klasörü")
    p.add_argument("--web-data", default=str(ROOT / "docs" / "data" / "report.js"),
                   help="Web sayfası için veri dosyası ('' verilirse yazılmaz)")
    return p.parse_args(argv)


def select_specs(only: str, include_gated: bool):
    if only:
        keys = [k.strip() for k in only.split(",") if k.strip()]
        known = {s.key for s in TOKENIZERS}
        unknown = [k for k in keys if k not in known]
        if unknown:
            raise SystemExit(f"Bilinmeyen tokenizer: {unknown}. Seçenekler: {sorted(known)}")
        return [s for s in TOKENIZERS if s.key in keys]
    return [s for s in TOKENIZERS if include_gated or not s.gated]


def fmt_table(rows: list[dict]) -> str:
    cols = [
        ("label", "Tokenizer", "{}"),
        ("algorithm", "Algoritma", "{}"),
        ("vocab_size", "Sözlük", "{:,}"),
        ("fertility", "Token/kelime ↓", "{:.2f}"),
        ("chars_per_token", "Karakter/token ↑", "{:.2f}"),
        ("single_token_words", "Tek token kelime ↑", "{:.1%}"),
        ("split_char_words", "Harfi bölünen kelime ↓", "{:.1%}"),
        ("boundary_f1", "Morfem sınırı F1 ↑", "{:.3f}"),
        ("boundary_precision", "Sınır kesinlik", "{:.3f}"),
        ("boundary_recall", "Sınır duyarlılık", "{:.3f}"),
        ("exact_match", "Tam eşleşme", "{:.1%}"),
        ("roundtrip", "Kayıpsız dönüş", "{:.0%}"),
    ]
    head = "| " + " | ".join(c[1] for c in cols) + " |"
    sep = "|" + "|".join("---" for _ in cols) + "|"
    lines = [head, sep]
    for r in rows:
        lines.append("| " + " | ".join(f.format(r[k]) for k, _, f in cols) + " |")
    return "\n".join(lines)


def main(argv=None) -> int:
    args = parse_args(argv)
    text_path = Path(args.text)
    try:
        lines = [ln for ln in text_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        gold = load_gold(args.gold)
    except (OSError, UnicodeDecodeError, ValueError) as e:
        print(f"HATA: {e}", file=sys.stderr)
        return 2
    if not any(True for ln in lines for _ in iter_words(ln)):
        print(f"HATA: {text_path} içinde hiç kelime yok (boş ya da yalnızca noktalama).",
              file=sys.stderr)
        return 2
    if not gold:
        print(f"HATA: {args.gold} içinde hiç altın kelime yok.", file=sys.stderr)
        return 2
    specs = select_specs(args.only, args.include_gated)
    print(f"Korpus: {text_path.name} ({len(lines)} satır) | Altın kelime: {len(gold)}")

    results, skipped, examples = [], [], {}
    for spec in specs:
        t0 = time.perf_counter()
        try:
            tok = load_tokenizer(spec)
        except Exception as e:  # ağ hatası, erişim izni vb.
            msg = f"{type(e).__name__}: {str(e).splitlines()[0][:200] if str(e) else ''}"
            print(f"  ATLANDI  {spec.label:<20} {msg}")
            skipped.append({"key": spec.key, "label": spec.label, "reason": msg})
            continue
        try:
            cm = corpus_metrics(tok, lines)
            bm, ex = boundary_metrics(tok, gold)
        except Exception as e:
            msg = f"ölçüm hatası: {type(e).__name__}: {e}"
            print(f"  ATLANDI  {spec.label:<20} {msg}")
            skipped.append({"key": spec.key, "label": spec.label, "reason": msg})
            continue
        examples[spec.key] = ex
        row = {
            "key": spec.key, "label": spec.label, "algorithm": spec.algorithm,
            "source": spec.name, "note": spec.note, "vocab_size": tok.vocab_size,
            **cm, **bm,
        }
        results.append(row)
        print(f"  OK       {spec.label:<20} token/kelime={cm['fertility']:.2f}  "
              f"sınır-F1={bm['boundary_f1']:.3f}  ({time.perf_counter() - t0:.1f} sn)")

    if not results:
        print("Hiçbir tokenizer yüklenemedi (internet bağlantısını kontrol et).", file=sys.stderr)
        return 1

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "corpus": {"file": text_path.name, "lines": len(lines),
                   "words": results[0]["n_words"]},
        "tokenizers": results,
        "skipped": skipped,
        "gold": [{"word": g.word, "morphs": list(g.morphs)} for g in gold],
        "examples": examples,
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "baseline.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                       encoding="utf-8")
    md = [f"# Taban ölçüm ({report['generated_at']})", "",
          f"Korpus: `{text_path.name}`, {len(lines)} satır, {report['corpus']['words']} kelime. "
          f"Altın küme: {len(gold)} kelime.", "", fmt_table(results), ""]
    if skipped:
        md += ["Atlananlar:", ""] + [f"- {s['label']}: {s['reason']}" for s in skipped] + [""]
    (out / "baseline.md").write_text("\n".join(md), encoding="utf-8")
    print(f"\nYazıldı: {out / 'baseline.json'} ve {out / 'baseline.md'}")

    if args.web_data:
        web = Path(args.web_data)
        web.parent.mkdir(parents=True, exist_ok=True)
        web.write_text("window.TURKTOK_REPORT = " + json.dumps(report, ensure_ascii=False) + ";\n",
                       encoding="utf-8")
        print(f"Yazıldı: {web}")
    print()
    print(fmt_table(results))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
