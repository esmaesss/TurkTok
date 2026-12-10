"""İnternet gerektirmeyen birim testleri:  python -m pytest -q"""
from pathlib import Path

import pytest

from turktok.metrics import (GoldWord, boundary_metrics, corpus_metrics, iter_words,
                             load_gold, word_boundaries)
from turktok.spans import (TokenSpan, neutralize_marker_offsets, spans_from_offsets,
                           spans_from_token_bytes)
from turktok.tokenizers import Encoding

ROOT = Path(__file__).resolve().parent.parent


# ------------------------------------------------------------------ spans
def test_token_bytes_mid_character_split():
    # " Çığ": 'Ç' = C3 87 ikiye bölünmüş (GPT-2 tam olarak bunu yapıyor)
    text = " Çığ"
    toks = [b" \xc3", b"\x87", "ığ".encode()]
    s = spans_from_token_bytes(text, toks)
    assert s[0] == TokenSpan(0, 2, True, False)  # harfin ortasında bitiyor
    assert s[1] == TokenSpan(1, 2, False, True)  # harfin ortasından başlıyor
    assert s[2] == TokenSpan(2, 4, True, True)
    assert s[0].partial and s[1].partial and not s[2].partial


def test_token_bytes_must_reconstruct_text():
    with pytest.raises(ValueError):
        spans_from_token_bytes("abc", [b"ab"])


def test_offsets_overlap_means_mid_character():
    # Hugging Face byte-level çıktısı: ('ĠÃ',(15,17)), ('ĩ',(16,17)), ('Ä±',(17,18))
    s = spans_from_offsets([(15, 17), (16, 17), (17, 18)])
    assert [x.clean_end for x in s] == [False, True, True]
    assert [x.clean_start for x in s] == [True, False, True]


def test_standalone_metaspace_is_not_a_character_split():
    # TURNA gerçek çıktısı: 'IŞIK' -> ('▁',(0,1)), ('IŞI',(0,3)), ('K',(3,4))
    offs = neutralize_marker_offsets(["\u2581", "IŞI", "K"], [(0, 1), (0, 3), (3, 4)])
    assert offs == [(0, 0), (0, 3), (3, 4)]
    s = spans_from_offsets(offs)
    assert not any(x.partial for x in s if not x.empty)
    # '▁ev' gibi gerçek karakter taşıyan token'lara dokunulmaz
    assert neutralize_marker_offsets(["\u2581ev"], [(0, 3)]) == [(0, 3)]


def test_offsets_ignore_empty_tokens():
    s = spans_from_offsets([(0, 2), (0, 0), (2, 4)])
    assert all(x.clean_end for x in s)


# ------------------------------------------------------------- gold & words
def test_gold_file_is_valid():
    gold = load_gold(ROOT / "data" / "gold_segmentations.tsv")
    assert len(gold) >= 50
    for g in gold:
        assert "".join(g.morphs) == g.word


def test_gold_boundaries():
    assert GoldWord("evlerimizden", ("ev", "ler", "imiz", "den")).boundaries == {2, 5, 9}
    assert GoldWord("kitap", ("kitap",)).boundaries == frozenset()


def test_bad_gold_line(tmp_path):
    p = tmp_path / "g.tsv"
    p.write_text("evler\tev+lar\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_gold(p)


def test_word_regex_keeps_apostrophe_suffix():
    text = "İstanbul'a gittim, 2025'te döndüm."
    words = [text[a:b] for a, b in iter_words(text)]
    assert words == ["İstanbul'a", "gittim", "2025'te", "döndüm"]


# ------------------------------------------------------- sahte tokenizer
class FixedPieces:
    """Her kelimeyi verilen parçalara bölen sahte tokenizer (boşluk ayrı token)."""

    def __init__(self, table):
        self.table = table

    def encode(self, text):
        spans, ids, pos = [], [], 0
        for part in text.split(" "):
            if pos > 0:  # boşluk token'ı
                spans.append(TokenSpan(pos - 1, pos, True, True))
                ids.append(0)
            for piece in self.table.get(part, [part] if part else []):
                spans.append(TokenSpan(pos, pos + len(piece), True, True))
                ids.append(1)
                pos += len(piece)
            pos += 1
        return Encoding(ids, spans)

    def decode(self, ids):
        return ""


def test_boundary_metrics_perfect_and_wrong():
    gold = [GoldWord("evlerde", ("ev", "ler", "de")), GoldWord("kitap", ("kitap",))]
    perfect = FixedPieces({"evlerde": ["ev", "ler", "de"], "kitap": ["kitap"]})
    m, _ = boundary_metrics(perfect, gold)
    assert m["boundary_f1"] == 1.0 and m["exact_match"] == 1.0

    wrong = FixedPieces({"evlerde": ["evl", "erde"], "kitap": ["ki", "tap"]})
    m, _ = boundary_metrics(wrong, gold)
    # tahmin: {3} ve {2}, altın: {2,5} ve {} -> TP=0, FP=2, FN=2
    assert m["boundary_precision"] == 0.0 and m["boundary_recall"] == 0.0
    assert m["exact_match"] == 0.0


def test_word_boundaries_pieces():
    tok = FixedPieces({"evlerde": ["ev", "lerde"]})
    clean, mid, pieces = word_boundaries(tok, "evlerde")
    assert clean == {2} and mid == 0
    assert [p["t"] for p in pieces] == ["ev", "lerde"]


def test_corpus_metrics_counts():
    tok = FixedPieces({"evlerde": ["ev", "ler", "de"]})
    m = corpus_metrics(tok, ["evlerde kitap"])
    # token: ev ler de ␣ kitap = 5, kelime: 2
    assert m["n_tokens"] == 5 and m["n_words"] == 2
    assert m["fertility"] == 2.5
    assert m["single_token_words"] == 0.5
