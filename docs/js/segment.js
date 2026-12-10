/*
 * Morfoskop: token -> görüntülenecek parça dönüşümleri.
 * Hem tarayıcıda (window.TurkTokSegment) hem Node'da (require) çalışır,
 * böylece testlerle doğrulanabilir.
 */
(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.TurkTokSegment = api;
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // GPT-2'nin bytes_to_unicode tablosunun tersi: görünür karakter -> byte
  const BYTE_OF_CHAR = (() => {
    const bs = [];
    for (let b = 0x21; b <= 0x7e; b++) bs.push(b);
    for (let b = 0xa1; b <= 0xac; b++) bs.push(b);
    for (let b = 0xae; b <= 0xff; b++) bs.push(b);
    const cs = bs.slice();
    let n = 0;
    for (let b = 0; b < 256; b++) {
      if (!bs.includes(b)) {
        bs.push(b);
        cs.push(256 + n);
        n++;
      }
    }
    const map = new Map();
    bs.forEach((b, i) => map.set(String.fromCodePoint(cs[i]), b));
    return map;
  })();

  const utf8 = new TextEncoder();

  /** Bir token dizgesini ham byte'lara çevirir. family: "bytelevel" | "sentencepiece" */
  function tokenToBytes(token, family) {
    if (family === "bytelevel") {
      const chars = Array.from(token);
      if (chars.every((c) => BYTE_OF_CHAR.has(c))) {
        return Uint8Array.from(chars.map((c) => BYTE_OF_CHAR.get(c)));
      }
      return utf8.encode(token); // özel token vb.
    }
    if (family === "sentencepiece") {
      const m = /^<0x([0-9A-Fa-f]{2})>$/.exec(token); // byte-fallback token'ı
      if (m) return Uint8Array.of(parseInt(m[1], 16));
      return utf8.encode(token.replace(/▁/g, " "));
    }
    throw new Error("Bilinmeyen family: " + family);
  }

  const strictDecoder = new TextDecoder("utf-8", { fatal: true });

  /**
   * Byte'ları parçalara ayırır: geçerli UTF-8 karakterleri metin olarak,
   * yarım kalan byte'ları (bölünmüş harfler) hex olarak.
   * Döner: [{ text, hex }]  (hex=true ise text "C4" gibi bir byte'tır)
   */
  function bytesToParts(bytes) {
    const parts = [];
    const pushText = (t) => {
      const last = parts[parts.length - 1];
      if (last && !last.hex) last.text += t;
      else parts.push({ text: t, hex: false });
    };
    let i = 0;
    while (i < bytes.length) {
      const b = bytes[i];
      let len = 0;
      if (b < 0x80) len = 1;
      else if (b >= 0xc2 && b <= 0xdf) len = 2;
      else if (b >= 0xe0 && b <= 0xef) len = 3;
      else if (b >= 0xf0 && b <= 0xf4) len = 4;
      let ok = len > 0 && i + len <= bytes.length;
      for (let k = 1; ok && k < len; k++) ok = (bytes[i + k] & 0xc0) === 0x80;
      if (ok) {
        try {
          pushText(strictDecoder.decode(bytes.subarray(i, i + len)));
          i += len;
          continue;
        } catch (e) {
          /* geçersiz dizi: aşağıda hex olarak yaz */
        }
      }
      parts.push({ text: b.toString(16).toUpperCase().padStart(2, "0"), hex: true });
      i += 1;
    }
    return parts;
  }

  /** Token listesini görüntülenecek parçalara çevirir. */
  function piecesFromTokens(tokens, family) {
    return tokens.map((tok) => {
      const parts = bytesToParts(tokenToBytes(tok, family));
      return { parts, partial: parts.some((p) => p.hex) };
    });
  }

  // Python tarafındaki WORD_RE ile aynı tanım: \w+(?:['’]\w+)*
  // (Python'da \w = harf + rakam + '_'; birleşen işaretler (\p{M}) dahil değil)
  const WORD_RE = /[\p{L}\p{N}_]+(?:['’][\p{L}\p{N}_]+)*/gu;

  function countWords(text) {
    const m = text.match(WORD_RE);
    return m ? m.length : 0;
  }

  return { tokenToBytes, bytesToParts, piecesFromTokens, countWords, BYTE_OF_CHAR };
});
