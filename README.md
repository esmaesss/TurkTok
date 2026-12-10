# TurkTok

Türkçe için daha iyi çalışan bir tokenizer geliştirme denemesi. Amaç sıfırdan bambaşka bir şey
yapmak değil. Mevcut yöntemleri (BPE, Unigram, morfolojik ön-bölme, alomorf normalizasyonu...)
ölçülebilir şekilde birleştirmek ve hangisinin gerçekten işe yaradığını kontrollü deneylerle görmek.

**Morfoskop** ([`docs/index.html`](docs/index.html)), projenin web sayfası: https://esmaesss.github.io/TurkTok/ (GitHub Pages açıldıktan sonra). Hazır tokenizer'ların Türkçe metni
nasıl böldüğünü yan yana gösterir.

## Aşama 0: Taban ölçümü (bu sürüm)

Hazır tokenizer'ları aynı Türkçe metin ve aynı altın morfem kümesi üzerinde ölçer:

| Tokenizer | Kaynak | Algoritma |
|---|---|---|
| GPT-2, GPT-4 (cl100k), GPT-4o (o200k) | `tiktoken` | Byte-level BPE |
| Qwen2.5 | `Qwen/Qwen2.5-7B` | Byte-level BPE |
| Cosmos GPT-2 (TR) | `ytu-ce-cosmos/turkish-gpt2` | Byte-level BPE (Türkçe) |
| BERTurk | `dbmdz/bert-base-turkish-cased` | WordPiece (Türkçe) |
| TURNA | `boun-tabi-LMG/TURNA` | Unigram (Türkçe; VBART ile aynı tokenizer) |
| Llama 3, Gemma 2 (isteğe bağlı) | erişim izni gerekir | BPE |

### Kurulum

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### Çalıştırma

```bash
python -m turktok.baseline                       # tüm açık tokenizer'lar
python -m turktok.baseline --only gpt2,o200k,turna
python -m turktok.baseline --text korpusum.txt   # kendi metninle (UTF-8, satır = paragraf)
HF_TOKEN=hf_xxx python -m turktok.baseline --include-gated   # Llama 3 / Gemma 2 dahil
python -m pytest -q                              # birim testleri (internet gerekmez)
```

Tek bir metni ya da kelimeyi elle incelemek için:

```bash
python -m turktok.show "Evlerimizden çıktık."
python -m turktok.show --seg ev+ler+imiz+den       # morfem sınırı puanıyla
```

Elle test senaryoları ve beklenen sonuçları: [TESTLER.md](TESTLER.md)

Çıktılar: `results/baseline.md` (tablo), `results/baseline.json` (tüm sayılar),
`docs/data/report.js` (web sayfasının verisi).

### Web sayfası

`docs/index.html` dosyasını tarayıcıda açman yeterli. Ya da:

```bash
python -m http.server 8000 -d docs     # http://localhost:8000
```

GitHub Pages için: *Settings → Pages → Branch: main, Folder: /docs*.
Canlı deneme bölümü tokenizer'ları tarayıcıda [transformers.js](https://huggingface.co/docs/transformers.js)
ile çalıştırır (ilk seferde Hugging Face'ten indirilir). BERTurk'ün `tokenizer.json` dosyası olmadığı için
yalnızca raporda yer alır.

## Metrikler

| Metrik | Anlamı |
|---|---|
| **Token/kelime** (fertility) ↓ | Kelime başına ortalama token |
| **Karakter/token** ↑ | Token başına ortalama karakter (sıkıştırma) |
| **Tek token kelime** ↑ | Hiç bölünmeyen kelimelerin oranı |
| **Harfi bölünen kelime** ↓ | En az bir harfi UTF-8 byte ortasından bölünen kelimeler (ç ğ ı ö ş ü İ 2 byte'tır) |
| **Morfem sınırı P / R / F1** | Token sınırları ile elle işaretlenmiş ek sınırlarının örtüşmesi |
| **Tam eşleşme** | Bölünmesi altın bölünmeyle birebir aynı olan kelimeler |
| **Kayıpsız dönüş** | `decode(encode(x)) == x` olan satırların oranı |

**Yorumlama notu:** Kelimeyi hiç bölmeyen bir tokenizer'ın morfem sınırı *kesinliği* yüksek,
*duyarlılığı* düşük çıkar. Bölmeyi abartan bir tokenizer'da ise tersi olur. Hedef hem sıkıştırması iyi
hem de böldüğü yerler doğru olan bir tokenizer, bu yüzden metriklere birlikte bakılmalı.

Harf ortasındaki bir token sınırı her zaman yanlış sınır sayılır.

## Altın küme

`data/gold_segmentations.tsv`: elle bölünmüş 79 kelime (çekim ve yapım ekleri, kaynaştırma harfleri,
ünsüz yumuşaması, ünlü düşmesi, tek morfemli kökler). Segmentasyon kuralları dosyanın başında yazıyor.
Küçük bir küme. Büyütmek, ileriki aşamaların ilk işlerinden biri.

## Proje yapısı

```
turktok/
  spans.py       token -> karakter aralığı (harf ortası bölünmeleri dahil)
  tokenizers.py  tokenizer listesi ve tiktoken / Hugging Face sarmalayıcıları
  metrics.py     korpus ve morfem sınırı metrikleri
  baseline.py    Aşama 0 komut satırı aracı
  show.py        tek metni tüm tokenizer'larla gösteren inceleme aracı
data/            örnek korpus ve altın segmentasyonlar
docs/            Morfoskop web sayfası (GitHub Pages)
results/         ölçüm çıktıları
tests/           birim testleri
```

## Yol haritası

- [x] **Aşama 0:** hazır tokenizer'ların taban ölçümü ve karşılaştırma sayfası
- [ ] **Aşama 1:** veri. FineWeb-2 `tur_Latn` alt kümesi, alanlara göre test kümeleri, Türkçe'ye özel normalizasyon (I/ı, İ/i)
- [ ] **Aşama 2:** aynı sözlük boyutunda tokenizer varyantları. BPE, Türkçe regex'li BPE, Unigram, morfolojik ön-bölme + BPE, ünlü uyumu farkındalığı olan ekler (arşifonem token'ları)
- [ ] **Aşama 3:** her varyantla aynı küçük GPT'yi eğitmek (nanoGPT)
- [ ] **Aşama 4:** bits-per-byte, TurBLiMP, morfolojik üretkenlik, ünlü uyumu ihlal oranı
- [ ] **Aşama 5:** Hugging Face'te yayın ve blog yazısı
