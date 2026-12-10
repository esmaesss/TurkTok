"""Tokenizer metrikleri.

Korpus metrikleri (düz metin üzerinde):
  * fertility            : token sayısı / kelime sayısı (düşük = daha verimli)
  * chars_per_token      : karakter / token (yüksek = daha verimli)
  * bytes_per_token      : UTF-8 byte / token
  * single_token_words   : tek bir token'a sığan kelimelerin oranı
  * split_char_words     : en az bir harfi byte ortasından bölünen kelimelerin oranı
  * roundtrip            : decode(encode(satır)) == satır olan satırların oranı
  * unk_rate             : bilinmeyen token ([UNK]) oranı

Morfem sınırı metrikleri (elle bölünmüş "altın" kelimeler üzerinde):
  * boundary_precision / recall / f1 : token sınırlarının morfem sınırlarıyla örtüşmesi
  * exact_match                      : token bölünmesi altın bölünmeyle birebir aynı olan kelimeler
"""
from __future__ import annotations

import bisect
import re
from dataclasses import dataclass
from pathlib import Path

from .spans import TokenSpan

# Bir "kelime": harf/rakam dizisi; kesme işaretiyle eklenen ek de aynı kelimeye
# dahil edilir (İstanbul'a = 1 kelime). Web sayfasındaki JS ile aynı tanım.
WORD_RE = re.compile(r"\w+(?:['’]\w+)*")


def iter_words(text: str):
    for m in WORD_RE.finditer(text):
        yield m.start(), m.end()


# ---------------------------------------------------------------- altın küme
@dataclass(frozen=True)
class GoldWord:
    word: str
    morphs: tuple[str, ...]

    @property
    def boundaries(self) -> frozenset[int]:
        """Kelime içindeki morfem sınırları (karakter offset'i, 0 ve len hariç)."""
        out, pos = set(), 0
        for m in self.morphs[:-1]:
            pos += len(m)
            out.add(pos)
        return frozenset(out)


def load_gold(path: str | Path) -> list[GoldWord]:
    gold: list[GoldWord] = []
    seen: set[str] = set()
    for lineno, raw in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) != 2:
            raise ValueError(f"{path}:{lineno}: 'kelime<TAB>segmentasyon' bekleniyordu: {raw!r}")
        word, seg = parts[0].strip(), parts[1].strip()
        morphs = tuple(seg.split("+"))
        if "".join(morphs) != word or any(not m for m in morphs):
            raise ValueError(f"{path}:{lineno}: segmentasyon kelimeyi vermiyor: {word} != {seg}")
        if word in seen:
            raise ValueError(f"{path}:{lineno}: tekrar eden kelime: {word}")
        seen.add(word)
        gold.append(GoldWord(word, morphs))
    return gold


# ---------------------------------------------------------- korpus metrikleri
def _overlapping(spans: list[TokenSpan], ends: list[int] | None, ws: int, we: int) -> list[TokenSpan]:
    """[ws, we) aralığıyla kesişen token'lar.

    `spans` boş olmayan token'lardan oluşmalı. `ends` sıralıysa hızlı yol
    (bisect) kullanılır, `ends` None ise tüm token'lar taranır.
    """
    if ends is None:
        return [s for s in spans if s.start < we and s.end > ws]
    out = []
    i = bisect.bisect_right(ends, ws)  # end > ws olan ilk token
    while i < len(spans) and spans[i].start < we:
        if spans[i].end > ws:
            out.append(spans[i])
        i += 1
    return out


def corpus_metrics(tok, lines: list[str]) -> dict:
    n_tokens = n_words = n_chars = n_bytes = 0
    single = split_words = roundtrip_ok = unk = 0
    for line in lines:
        enc = tok.encode(line)
        spans = [s for s in enc.spans if not s.empty]
        ends = [s.end for s in spans]
        starts = [s.start for s in spans]
        if ends != sorted(ends) or starts != sorted(starts):
            ends = None  # beklenmedik sıralama: yavaş ama güvenli yol
        n_tokens += len(enc.ids)
        n_chars += len(line)
        n_bytes += len(line.encode("utf-8"))
        unk += enc.unk_count
        if tok.decode(enc.ids) == line:
            roundtrip_ok += 1
        for ws, we in iter_words(line):
            n_words += 1
            toks = _overlapping(spans, ends, ws, we)
            if len(toks) == 1:
                single += 1
            if any((not s.clean_end) and ws < s.end <= we for s in toks):
                split_words += 1
    if n_words == 0 or n_tokens == 0:
        raise ValueError("Korpusta kelime/token yok.")
    return {
        "n_tokens": n_tokens,
        "n_words": n_words,
        "fertility": n_tokens / n_words,
        "chars_per_token": n_chars / n_tokens,
        "bytes_per_token": n_bytes / n_tokens,
        "single_token_words": single / n_words,
        "split_char_words": split_words / n_words,
        "roundtrip": roundtrip_ok / len(lines),
        "unk_rate": unk / n_tokens,
    }


# --------------------------------------------------- morfem sınırı metrikleri
def word_boundaries(tok, word: str) -> tuple[set[int], int, list[dict]]:
    """Kelimeyi (cümle ortasındaymış gibi başına boşluk koyarak) tokenize eder.

    Döner: (temiz sınırlar, harf ortasındaki sınır sayısı, gösterim için parçalar)
    """
    text = " " + word
    enc = tok.encode(text)
    clean: set[int] = set()
    mid_char = 0
    pieces: list[dict] = []
    for s in enc.spans:
        if s.empty:
            continue
        # Kelimenin içine düşen kısım (baştaki boşluk hariç)
        a, b = max(s.start, 1), min(s.end, len(text))
        if b > a:
            pieces.append({"t": text[a:b], "partial": s.partial})
        e = s.end - 1  # kelimeye göre offset
        if 0 < e < len(word):
            if s.clean_end:
                clean.add(e)
            else:
                mid_char += 1
    return clean, mid_char, pieces


def boundary_metrics(tok, gold: list[GoldWord]) -> tuple[dict, dict]:
    tp = fp = fn = exact = 0
    examples: dict[str, dict] = {}
    for g in gold:
        pred, mid_char, pieces = word_boundaries(tok, g.word)
        gb = g.boundaries
        w_tp = len(pred & gb)
        w_fp = len(pred - gb) + mid_char  # harf ortasındaki sınır hiçbir zaman doğru değildir
        w_fn = len(gb - pred)
        is_exact = pred == gb and mid_char == 0
        tp, fp, fn, exact = tp + w_tp, fp + w_fp, fn + w_fn, exact + is_exact
        examples[g.word] = {"pieces": pieces, "tp": w_tp, "fp": w_fp, "fn": w_fn,
                            "exact": is_exact}
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return (
        {
            "boundary_precision": p,
            "boundary_recall": r,
            "boundary_f1": f1,
            "exact_match": exact / len(gold),
            "n_gold_words": len(gold),
        },
        examples,
    )
