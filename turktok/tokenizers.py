"""Karşılaştırılan tokenizer'lar ve onları ortak bir arayüze saran sınıflar."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from .spans import (TokenSpan, neutralize_marker_offsets, spans_from_offsets,
                    spans_from_token_bytes)


@dataclass
class TokenizerSpec:
    key: str  # kısa, benzersiz kimlik (rapor ve web sayfası bunu kullanır)
    label: str  # insanların okuyacağı ad
    backend: str  # "tiktoken" veya "hf"
    name: str  # tiktoken kodlama adı veya Hugging Face repo kimliği
    algorithm: str  # "Byte-level BPE", "Unigram", "WordPiece" ...
    note: str = ""
    gated: bool = False  # HF'de erişim izni + HF_TOKEN gerektirir


# Not: VBART (vngrs-ai) tokenizer'ı TURNA ile neredeyse birebir aynı
# (32k sözlüğün 31.994 token'ı aynı ID'de), bu yüzden ayrıca eklenmedi.
TOKENIZERS: list[TokenizerSpec] = [
    TokenizerSpec("gpt2", "GPT-2", "tiktoken", "gpt2", "Byte-level BPE",
                  "Ağırlıklı İngilizce veriyle eğitilmiş (2019)."),
    TokenizerSpec("cl100k", "GPT-4 (cl100k)", "tiktoken", "cl100k_base", "Byte-level BPE",
                  "GPT-3.5/GPT-4 tokenizer'ı."),
    TokenizerSpec("o200k", "GPT-4o (o200k)", "tiktoken", "o200k_base", "Byte-level BPE",
                  "Çok dilli veriyle genişletilmiş 200k sözlük."),
    TokenizerSpec("qwen25", "Qwen2.5", "hf", "Qwen/Qwen2.5-7B", "Byte-level BPE",
                  "Çok dilli, ~151k sözlük."),
    TokenizerSpec("cosmos_gpt2", "Cosmos GPT-2 (TR)", "hf", "ytu-ce-cosmos/turkish-gpt2",
                  "Byte-level BPE", "Türkçe veriyle sıfırdan eğitilmiş GPT-2 tokenizer'ı."),
    TokenizerSpec("berturk", "BERTurk", "hf", "dbmdz/bert-base-turkish-cased", "WordPiece",
                  "Türkçe BERT; metni normalize eder (boşlukları atar)."),
    TokenizerSpec("turna", "TURNA", "hf", "boun-tabi-LMG/TURNA", "Unigram (SentencePiece)",
                  "Türkçe; VNGRS/VBART tokenizer'ı ile aynı."),
    TokenizerSpec("llama3", "Llama 3", "hf", "meta-llama/Meta-Llama-3-8B", "Byte-level BPE",
                  "Erişim izni gerekir.", gated=True),
    TokenizerSpec("gemma2", "Gemma 2", "hf", "google/gemma-2-9b", "BPE (SentencePiece)",
                  "Erişim izni gerekir.", gated=True),
]


@dataclass
class Encoding:
    ids: list[int]
    spans: list[TokenSpan]
    unk_count: int = 0
    extra: dict = field(default_factory=dict)


class TiktokenTokenizer:
    def __init__(self, spec: TokenizerSpec):
        import tiktoken

        self.spec = spec
        self._enc = tiktoken.get_encoding(spec.name)
        self.vocab_size = self._enc.n_vocab

    def encode(self, text: str) -> Encoding:
        # disallowed_special=() -> "<|endoftext|>" gibi metinler sıradan metin sayılır
        ids = self._enc.encode(text, disallowed_special=())
        token_bytes = [self._enc.decode_single_token_bytes(i) for i in ids]
        return Encoding(ids, spans_from_token_bytes(text, token_bytes))

    def decode(self, ids: list[int]) -> str:
        return self._enc.decode(ids)


class HFTokenizer:
    def __init__(self, spec: TokenizerSpec):
        from transformers import AutoTokenizer
        from transformers.utils import logging as hf_logging

        hf_logging.set_verbosity_error()
        self.spec = spec
        token = os.environ.get("HF_TOKEN") or None
        self._tok = AutoTokenizer.from_pretrained(spec.name, token=token)
        if not self._tok.is_fast:
            raise RuntimeError("Offset bilgisi için 'fast' tokenizer gerekli.")
        self.vocab_size = len(self._tok)
        self._unk = self._tok.unk_token_id

    def encode(self, text: str) -> Encoding:
        enc = self._tok(text, add_special_tokens=False, return_offsets_mapping=True)
        ids = list(enc["input_ids"])
        tokens = self._tok.convert_ids_to_tokens(ids)
        offsets = neutralize_marker_offsets(tokens, enc["offset_mapping"])
        spans = spans_from_offsets(offsets)
        unk = sum(1 for i in ids if self._unk is not None and i == self._unk)
        return Encoding(ids, spans, unk_count=unk)

    def decode(self, ids: list[int]) -> str:
        return self._tok.decode(ids, skip_special_tokens=False, clean_up_tokenization_spaces=False)


def load_tokenizer(spec: TokenizerSpec):
    if spec.backend == "tiktoken":
        return TiktokenTokenizer(spec)
    if spec.backend == "hf":
        return HFTokenizer(spec)
    raise ValueError(f"Bilinmeyen backend: {spec.backend}")
