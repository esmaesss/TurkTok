# Manuel test senaryoları

Tüm komutlar repo kök dizininde, sanal ortam açıkken çalıştırılır:

```bash
cd ~/TurkTok
source .venv/bin/activate
```

`python -m turktok.show` çıktısında: `|` token sınırı, `␣` boşluk, `*` harfin yalnızca bir byte'ını
taşıyan token. `--seg` ile verilen kelimede **D** = doğru sınır, **Y** = yanlış sınır,
**K** = kaçırılan sınır.

---

## A. Otomatik testler ve ana ölçüm

| # | Komut | Beklenen |
|---|---|---|
| A1 | `python -m pytest -q` | `12 passed` |
| A2 | `python -m turktok.baseline` | 7 satır `OK`, 0 `ATLANDI`. Token/kelime: GPT-2 **3.90**, cl100k **3.19**, o200k **2.31**, Qwen2.5 **2.72**, Cosmos **1.39**, BERTurk **1.50**, TURNA **1.43** |
| A3 | `python -m turktok.baseline --only gpt2,turna` | Yalnızca 2 satır (GPT-2 ve TURNA) |
| A4 | `python -m turktok.baseline --include-gated` | 7 `OK` ve 2 `ATLANDI` (Llama 3, Gemma 2: `gated repo`). Program çökmez. ⚠️ Bu komut `docs/data/report.js` dosyasını da günceller. Sonra A2'yi tekrar çalıştır. |

## B. Hatalı girdiler (program çökmemeli, açık mesaj vermeli)

| # | Hazırlık / komut | Beklenen |
|---|---|---|
| B1 | `printf '' > /tmp/bos.txt` sonra `python -m turktok.baseline --text /tmp/bos.txt` | `HATA: ... içinde hiç kelime yok`, çıkış kodu 2 |
| B2 | `printf '!!! ???\n' > /tmp/nokta.txt` sonra `... --text /tmp/nokta.txt` | B1 ile aynı mesaj |
| B3 | `python -m turktok.baseline --text yok.txt` | `HATA: [Errno 2] No such file or directory: 'yok.txt'` |
| B4 | `printf 'evler\tev+lar\n' > /tmp/kotu.tsv` sonra `... --gold /tmp/kotu.tsv` | `HATA: ...:1: segmentasyon kelimeyi vermiyor: evler != ev+lar` |
| B5 | `python -m turktok.baseline --only abc` | `Bilinmeyen tokenizer: ['abc']. Seçenekler: [...]` |
| B6 | `python -m turktok.show ""` | `HATA: metin boş.` |
| B7 | `python -m turktok.show --seg ev++ler` | `HATA: --seg içinde boş parça var` |
| B8 | `python -m turktok.show evler --seg ev+ler+de` | `HATA: metin ('evler') ile --seg ('evlerde') aynı kelime değil.` |
| B9 | `python -m turktok.show` | `error: bir metin ya da --seg vermelisin` |

Çıkış kodunu görmek için komuttan hemen sonra `echo $?` yaz.

## C. Morfem sınırları (`--seg`)

| # | Komut | Beklenen |
|---|---|---|
| C1 | `python -m turktok.show --seg ev+ler+imiz+den` | GPT-4o: `ev\|ler\|imiz\|den` **✓ tam eşleşme**. GPT-2 / cl100k / Qwen: `ev\|ler\|im\|iz\|den` D=3 Y=1 K=0. Cosmos ve TURNA: `ev\|lerimizden` D=1 Y=0 K=2. BERTurk: `evleri\|mi\|z\|den` D=1 Y=2 K=2 |
| C2 | `python -m turktok.show --seg kitab+ı` | Yalnızca GPT-4o ✓ (`kitab\|ı`). GPT-2 ve cl100k: `kit\|ab\|ı` D=1 Y=1. Qwen, Cosmos, BERTurk, TURNA: `kitabı` (bölmez) K=1 |
| C3 | `python -m turktok.show --seg kitap` | Bölünmemesi gereken kök: o200k, Cosmos, BERTurk, TURNA ✓. GPT-2, cl100k, Qwen: `kit\|ap` Y=1 |
| C4 | `python -m turktok.show --seg Çekoslovakya+lı+laş+tır+a+ma+dık+lar+ımız+dan` | Doğru sınırlar `[12, 14, 17, 20, 21, 23, 26, 29, 33]`. Hiçbiri tam eşleşmez. GPT-2 `Ç*\|Ç*\|ek...` ile başlar, D=5 Y=15 K=4 |

## D. Türkçe'ye özgü uç durumlar

| # | Komut | Beklenen |
|---|---|---|
| D1 | `python -m turktok.show "Çığ" --only gpt2,cl100k,o200k` | GPT-2: token=4, `Ç*\|Ç*\|ı\|ğ` ("Ç" ikiye bölünüyor). cl100k ve o200k: token=2, `Ç\|ığ` |
| D2 | `python -m turktok.show "IŞIK ışık İSTANBUL istanbul"` | Kelime: 4. GPT-2 token=18 (`Ş*` ve `İ*` bölünür). cl100k token=15. o200k ve Qwen token=13. Cosmos ve BERTurk token=5. TURNA token=6: `␣\|IŞI\|K\|ışık\|İSTANBUL\|istanbul` (yıldız **yok**) |
| D3 | `python -m turktok.show "Bugun hava cok guzel"` (ASCII'leştirilmiş) | Kelime: 4. Hiçbir satırda `*` yok. Cosmos, BERTurk, TURNA token=5. o200k token=6 |
| D4 | `python -m turktok.show "Merhaba 👋 dünya"` | Kelime: **2** (emoji kelime sayılmaz). Byte-level olanlarda `👋*\|👋*` (4 byte'lık emoji ikiye bölünür). BERTurk ve TURNA `kayıpsız=HAYIR` (emoji bilinmeyen token olur) |
| D5 | Tablonun altındaki komut | Çökmez. Özel token sıradan metin gibi bölünür: GPT-2 token=10, o200k token=9 |
| D6 | `python -m turktok.show "İstanbul'a 2025'te gittim." --only o200k,turna` | Kelime: **3** (kesme işaretli ekler kelimeye dahil). o200k token=11, TURNA token=9 |
| D7 | `python -m turktok.show "Sözleşmenin feshedilmesi hâlinde" --only gpt2,berturk,turna` | GPT-2 token=18, BERTurk token=7, TURNA token=5: `Sözleşme\|nin\|feshedil\|mesi\|hâlinde` |
| D8 | `python -m turktok.show "   " --only o200k` | Kelime: 0, `token/kelime=-` (sıfıra bölme hatası olmaz) |

D5 komutu:

```bash
python -m turktok.show "<|endoftext|> merhaba" --only gpt2,o200k
```

## E. Web sayfası

Önce `python -m http.server 8000 -d docs`, sonra tarayıcıda `http://localhost:8000`.
Ya da dosyayı doğrudan aç: `explorer.exe "$(wslpath -w docs/index.html)"`

| # | Adım | Beklenen |
|---|---|---|
| E1 | Sayfayı aç | 6 grafik, 7 satırlık tablo. Altın küme bölümünde "evlerimizden" seçili. GPT-4o satırında **✓ tam eşleşme** |
| E2 | Varsayılan metinle **Tokenize et** (Qwen kapalı) | GPT-2 **60** token (6 yarım harfli), cl100k **44**, o200k **32**, Cosmos **20**, TURNA **19**. Altta "9 kelime" |
| E3 | Qwen2.5'i işaretle, tekrar çalıştır | Qwen2.5 **38** token |
| E4 | Metin: `Çığ` | GPT-2: 4 token, ilk iki kutucuk kesikli kırmızı `C3` ve `87`. Diğerleri 2 token |
| E5 | Metin: `IŞIK ışık` | GPT-2 9 token ve cl100k 7 token, ikisinde de `C5 9E` (Ş) kesikli. o200k 5 token. TURNA 4 token: `␣ \| IŞI \| K \| ␣ışık` |
| E6 | Metin: `Merhaba 👋 dünya` | "2 kelime". Byte-level olanlarda emoji `F0 9F 91` + `8B` olarak bölünmüş görünür. TURNA'da tek parça |
| E7 | Metni silip **Tokenize et** | "Önce bir metin yazın." |
| E8 | Sadece boşluk yazıp **Tokenize et** | "Önce bir metin yazın." |
| E9 | Tüm kutucukların işaretini kaldır | "En az bir tokenizer seçin." |
| E10 | Metin kutusunda **Ctrl+Enter** | Butona basmakla aynı sonuç |
| E11 | Altın kümede **Rastgele** butonuna bas | Rastgele bir kelime ve onun 7 tokenizer satırı gelir |
| E12 | Grafikteki bir çubuğun üzerine gel | İpucu kutusunda tokenizer adı, değer, algoritma ve sözlük boyutu |
| E13 | İnterneti kesip yeni bir tokenizer seç | O kartta "Yüklenemedi: ..." yazar, diğerleri etkilenmez |

## Python ve web neden aynı sonucu vermeli?

Web sayfası tokenizer'ları tarayıcıda transformers.js ile, Python ise tiktoken / transformers ile
çalıştırır. İkisinin token sayıları aynı olmalıdır (örnek korpusta 6 tokenizer'da birebir doğrulandı).
Fark görürsen bu bir hatadır, bildir.
