"""Token -> karakter aralığı (span) dönüşümleri.

Farklı tokenizer kütüphaneleri token'ların metnin neresine denk geldiğini farklı
biçimlerde verir:

* tiktoken: her token'ın ham byte'larını verir. Türkçe harfler (ç, ğ, ı, ö, ş, ü,
  İ ...) UTF-8'de 2 byte olduğu için bir token bir harfin *ortasında* bitebilir.
* Hugging Face "fast" tokenizer'lar: karakter offset'leri verir. Byte-level
  BPE bir harfi ikiye böldüğünde, iki token da aynı harfi kapsayan
  *üst üste binen* offset'ler alır, ör. ('ĠÃ', (15, 17)) ve ('ĩ', (16, 17)).

Bu modül ikisini de ortak bir gösterime çevirir: TokenSpan.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence


@dataclass(frozen=True)
class TokenSpan:
    start: int  # karakter offset'i (dahil)
    end: int  # karakter offset'i (hariç)
    clean_start: bool  # False -> token bir harfin ortasından başlıyor
    clean_end: bool  # False -> token bir harfin ortasında bitiyor

    @property
    def empty(self) -> bool:
        return self.end <= self.start

    @property
    def partial(self) -> bool:
        """Token bir harfin yalnızca bir kısmını (bazı byte'larını) içeriyor mu?"""
        return not (self.clean_start and self.clean_end)


def spans_from_token_bytes(text: str, token_bytes: Sequence[bytes]) -> list[TokenSpan]:
    """tiktoken gibi byte döndüren tokenizer'lar için.

    Byte sınırlarını karakter sınırlarına çevirir. Harf ortasında kalan bir
    sınır için span yarım kalan harfi kapsayacak şekilde genişletilir ve
    clean_start / clean_end False olur.
    """
    data = text.encode("utf-8")
    if b"".join(token_bytes) != data:
        raise ValueError("Token byte'ları birleştirildiğinde metnin kendisi elde edilmiyor.")

    # owner[b] = b. byte'ı içeren karakterin indeksi; owner[len(data)] = len(text)
    owner: list[int] = []
    is_boundary = [False] * (len(data) + 1)
    pos = 0
    for i, ch in enumerate(text):
        is_boundary[pos] = True
        n = len(ch.encode("utf-8"))
        owner.extend([i] * n)
        pos += n
    owner.append(len(text))
    is_boundary[len(data)] = True

    spans: list[TokenSpan] = []
    b0 = 0
    for tb in token_bytes:
        b1 = b0 + len(tb)
        if b1 == b0:  # boş token (pratikte olmaz ama güvenli olsun)
            c = owner[b0]
            spans.append(TokenSpan(c, c, True, True))
            continue
        start = owner[b0]
        end = owner[b1] if is_boundary[b1] else owner[b1 - 1] + 1
        spans.append(TokenSpan(start, end, is_boundary[b0], is_boundary[b1]))
        b0 = b1
    return spans


METASPACE = "▁"  # SentencePiece'in boşluk işareti: ▁


def neutralize_marker_offsets(tokens: Sequence[str],
                              offsets: Sequence[tuple[int, int]]) -> list[tuple[int, int]]:
    """Yalnızca '▁' karakterlerinden oluşan token'ları sıfır uzunluklu yapar.

    SentencePiece bazen kelimenin başına tek başına bir '▁' token'ı koyar ve
    Hugging Face bu token'a sonraki harfin offset'ini verir:
        'IŞIK' -> [('▁', (0, 1)), ('IŞI', (0, 3)), ('K', (3, 4))]
    Bu token metinden harf tüketmez; aksi halde çakışma yanlışlıkla
    "harf ortasından bölünme" sanılır.
    """
    out = []
    for t, (a, b) in zip(tokens, offsets):
        if t and set(t) == {METASPACE}:
            out.append((a, a))
        else:
            out.append((a, b))
    return out


def spans_from_offsets(offsets: Sequence[tuple[int, int]]) -> list[TokenSpan]:
    """Hugging Face offset_mapping için.

    Bir sonraki (boş olmayan) token mevcut token bitmeden başlıyorsa, iki token
    aynı harfi paylaşıyor demektir: sınır harfin ortasındadır.
    """
    offs = [(int(a), int(b)) for a, b in offsets]
    n = len(offs)
    clean_end = [True] * n
    clean_start = [True] * n
    prev = -1  # en son boş olmayan token'ın indeksi
    for i, (a, b) in enumerate(offs):
        if b <= a:
            continue
        if prev >= 0 and a < offs[prev][1]:
            clean_end[prev] = False
            clean_start[i] = False
        prev = i
    return [TokenSpan(a, b, clean_start[i], clean_end[i]) for i, (a, b) in enumerate(offs)]
