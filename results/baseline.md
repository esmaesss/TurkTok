# Taban ölçüm (2026-12-10T13:17:36+00:00)

Korpus: `sample_tr.txt`, 7 satır, 262 kelime. Altın küme: 79 kelime.

| Tokenizer | Algoritma | Sözlük | Token/kelime ↓ | Karakter/token ↑ | Tek token kelime ↑ | Harfi bölünen kelime ↓ | Morfem sınırı F1 ↑ | Sınır kesinlik | Sınır duyarlılık | Tam eşleşme | Kayıpsız dönüş |
|---|---|---|---|---|---|---|---|---|---|---|---|
| GPT-2 | Byte-level BPE | 50,257 | 3.90 | 2.03 | 16.0% | 6.1% | 0.399 | 0.295 | 0.618 | 6.3% | 100% |
| GPT-4 (cl100k) | Byte-level BPE | 100,277 | 3.19 | 2.49 | 21.8% | 0.0% | 0.425 | 0.353 | 0.535 | 6.3% | 100% |
| GPT-4o (o200k) | Byte-level BPE | 200,019 | 2.31 | 3.43 | 36.3% | 0.0% | 0.458 | 0.464 | 0.452 | 17.7% | 100% |
| Qwen2.5 | Byte-level BPE | 151,665 | 2.72 | 2.92 | 29.8% | 0.0% | 0.413 | 0.385 | 0.446 | 10.1% | 100% |
| Cosmos GPT-2 (TR) | Byte-level BPE | 50,257 | 1.39 | 5.70 | 79.8% | 0.4% | 0.297 | 0.763 | 0.185 | 7.6% | 100% |
| BERTurk | WordPiece | 32,000 | 1.50 | 5.31 | 73.7% | 0.0% | 0.283 | 0.604 | 0.185 | 6.3% | 43% |
| TURNA | Unigram (SentencePiece) | 32,100 | 1.43 | 5.55 | 76.0% | 0.0% | 0.320 | 0.744 | 0.204 | 6.3% | 100% |
