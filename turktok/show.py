"""Tek bir metni tüm tokenizer'larla bölüp gösterir (elle test için).

Kullanım:
    python -m turktok.show "Evlerimizden çıktık."
    python -m turktok.show "Çığ" --only gpt2,o200k
    python -m turktok.show --seg ev+ler+imiz+den          # tek kelime + morfem sınırı puanı

Gösterim: token'lar | ile ayrılır, ␣ = boşluk, * = harfin yalnızca bir kısmını (byte) taşıyan token.
"""
from __future__ import annotations

import argparse
import sys

from .metrics import GoldWord, iter_words, word_boundaries
from .tokenizers import TOKENIZERS, load_tokenizer


def show_piece(text: str, partial: bool) -> str:
    t = text.replace(" ", "␣").replace("\n", "↵").replace("\t", "⇥")
    return t + ("*" if partial else "")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Metni tokenizer'larla böl ve göster")
    p.add_argument("text", nargs="?", default=None, help="Bölünecek metin")
    p.add_argument("--seg", default=None,
                   help="Tek kelimenin doğru bölünmesi, ör. ev+ler+imiz+den (puanlama yapılır)")
    p.add_argument("--only", default="", help="Virgülle ayrılmış tokenizer anahtarları")
    p.add_argument("--include-gated", action="store_true")
    args = p.parse_args(argv)

    gold = None
    if args.seg is not None:
        morphs = tuple(args.seg.split("+"))
        if any(not m for m in morphs):
            print("HATA: --seg içinde boş parça var (ör. 'ev++ler').", file=sys.stderr)
            return 2
        gold = GoldWord("".join(morphs), morphs)
        if args.text is not None and args.text != gold.word:
            print(f"HATA: metin ({args.text!r}) ile --seg ({gold.word!r}) aynı kelime değil.",
                  file=sys.stderr)
            return 2
        text = gold.word
    elif args.text is not None:
        text = args.text
    else:
        p.error("bir metin ya da --seg vermelisin")

    if not text:
        print("HATA: metin boş.", file=sys.stderr)
        return 2

    keys = [k.strip() for k in args.only.split(",") if k.strip()]
    known = {s.key for s in TOKENIZERS}
    if [k for k in keys if k not in known]:
        print(f"HATA: bilinmeyen tokenizer. Seçenekler: {sorted(known)}", file=sys.stderr)
        return 2
    if keys:
        specs = [s for s in TOKENIZERS if s.key in keys]
    else:
        specs = [s for s in TOKENIZERS if args.include_gated or not s.gated]

    n_words = sum(1 for _ in iter_words(text))
    print(f"Metin: {text!r}  | kelime: {n_words}")
    if gold:
        print(f"Doğru bölünme: {'|'.join(gold.morphs)}  sınırlar={sorted(gold.boundaries)}")
    print()
    for spec in specs:
        try:
            tok = load_tokenizer(spec)
        except Exception as e:
            print(f"{spec.label:<18} ATLANDI ({type(e).__name__})")
            continue
        if gold:
            pred, mid, pieces = word_boundaries(tok, gold.word)
            gb = gold.boundaries
            tp, fp, fn = len(pred & gb), len(pred - gb) + mid, len(gb - pred)
            exact = "✓ tam eşleşme" if pred == gb and mid == 0 else ""
            shown = "|".join(show_piece(x["t"], x["partial"]) for x in pieces)
            print(f"{spec.label:<18} {shown:<45} D={tp} Y={fp} K={fn} {exact}")
        else:
            enc = tok.encode(text)
            # Boş span = yalnızca boşluk işareti olan token (ör. SentencePiece '▁'): ␣ göster
            shown = "|".join("␣" if s.empty else show_piece(text[s.start:s.end], s.partial)
                             for s in enc.spans)
            fert = f"{len(enc.ids) / n_words:.2f}" if n_words else "-"
            rt = "evet" if tok.decode(enc.ids) == text else "HAYIR"
            print(f"{spec.label:<18} token={len(enc.ids):<3} token/kelime={fert:<5} "
                  f"kayıpsız={rt:<5} {shown}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
