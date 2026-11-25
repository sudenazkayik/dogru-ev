"""Mevzuat RAG'ı: app/mevzuat/*.md bölümlerinde BM25 araması (Lewis vd., 2020).

Ajan, bulgularını bu derlemden aldığı madde metnine dayandırır; böylece model hükmü uydurmaz,
kullanıcıya hangi maddeye dayandığını gösterir.

shortcut: sözcük kökü eşleşmeli BM25; eş anlamlıları bulamaz. Derlem yüzlerce belgeye çıkarsa
pgvector + çok dilli gömme modeliyle anlamsal aramaya geçilir.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

KLASOR = Path(__file__).parent / "mevzuat"
_KUCUK = str.maketrans("İIÇĞÖŞÜÂ", "iıçğöşüa")
_DURAK = {"ve", "veya", "ile", "bir", "bu", "da", "de", "için", "olan", "olarak", "gibi", "ne", "mi", "md"}
K1, B = 1.5, 0.75


@dataclass(frozen=True)
class Parca:
    kaynak: str
    baslik: str
    metin: str


def _kokler(metin: str) -> list[str]:
    # Türkçe eklemeli; ilk 5 harf "balkonlar/balkonu/balkon" gibi çekimleri aynı köke indirir.
    sozcukler = re.findall(r"\w+", metin.translate(_KUCUK).lower())
    return [s[:5] for s in sozcukler if len(s) > 1 and s not in _DURAK]


@lru_cache
def _derlem() -> tuple[list[Parca], list[Counter], dict[str, int], float]:
    parcalar: list[Parca] = []
    for dosya in sorted(KLASOR.glob("*.md")):
        bas, *bolumler = dosya.read_text(encoding="utf-8").split("\n## ")
        kaynak = bas.splitlines()[0].removeprefix("# ").strip()
        for bolum in bolumler:
            baslik, _, metin = bolum.partition("\n")
            parcalar.append(Parca(kaynak, baslik.strip(), metin.strip()))
    # Başlık (madde adı) iki kez sayılır: "net alan" sorgusu "Eklenti net alanı" yerine asıl tanımı bulsun.
    sayaclar = [Counter(_kokler(f"{p.baslik} {p.baslik} {p.metin}")) for p in parcalar]
    df: Counter = Counter()
    for s in sayaclar:
        df.update(s.keys())
    ort = sum(sum(s.values()) for s in sayaclar) / max(len(sayaclar), 1)
    return parcalar, sayaclar, dict(df), ort


def madde(baslik: str) -> Parca | None:
    """Başlığı verilen bölüm. Kural bulguları dayandıkları maddeyi bilir; aramaya gerek yoktur."""
    return next((p for p in _derlem()[0] if p.baslik.startswith(baslik)), None)


def ara(sorgu: str, k: int = 3) -> list[Parca]:
    parcalar, sayaclar, df, ort = _derlem()
    n = len(parcalar)
    terimler = set(_kokler(sorgu))
    puanli = []
    for parca, sayac in zip(parcalar, sayaclar):
        uzunluk = sum(sayac.values())
        puan = 0.0
        for t in terimler:
            f = sayac.get(t, 0)
            if f:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                puan += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * uzunluk / ort))
        if puan > 0:
            puanli.append((puan, parca))
    puanli.sort(key=lambda x: -x[0])
    return [p for _, p in puanli[:k]]
