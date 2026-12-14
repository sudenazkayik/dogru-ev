"""Mevzuat RAG'ı: app/mevzuat/*.md bölümlerinde arama (Lewis vd., 2020).

Ajan, bulgularını bu derlemden aldığı madde metnine dayandırır; böylece model hükmü uydurmaz,
kullanıcıya hangi maddeye dayandığını gösterir.

Getirme hibrittir: sözcük kökü eşleşmeli BM25 + çok dilli gömme modeli (GOMME_MODEL, ör. bge-m3),
Reciprocal Rank Fusion ile birleşir. BM25 tam terimleri ("bodrum kat"), gömme eş anlamlıları ("ceza" ~
"yaptırım") yakalar. Gömme modeli ayarlı değilse ya da servis hata verirse yalnızca BM25 çalışır.
"""

import logging
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import httpx

from app.config import get_settings

log = logging.getLogger(__name__)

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


def bm25_sirasi(sorgu: str) -> list[int]:
    """Sorgu terimlerinden en az birini içeren parçaların indeksleri, BM25 puanına göre."""
    parcalar, sayaclar, df, ort = _derlem()
    n = len(parcalar)
    terimler = set(_kokler(sorgu))
    puanli = []
    for i, sayac in enumerate(sayaclar):
        uzunluk = sum(sayac.values())
        puan = 0.0
        for t in terimler:
            f = sayac.get(t, 0)
            if f:
                idf = math.log(1 + (n - df[t] + 0.5) / (df[t] + 0.5))
                puan += idf * f * (K1 + 1) / (f + K1 * (1 - B + B * uzunluk / ort))
        if puan > 0:
            puanli.append((puan, i))
    puanli.sort(key=lambda x: -x[0])
    return [i for _, i in puanli]


def _gomme(metinler: list[str]) -> list[list[float]]:
    """OpenAI biçimli /embeddings (Ollama, vLLM...). Vektörler birim uzunluğa indirilir."""
    s = get_settings()
    basliklar = {"Authorization": f"Bearer {s.llm_anahtar}"} if s.llm_anahtar else {}
    yanit = httpx.post(f"{(s.gomme_url or s.llm_url).rstrip('/')}/embeddings", headers=basliklar,
                       timeout=s.llm_zaman_asimi_sn, json={"model": s.gomme_model, "input": metinler})
    yanit.raise_for_status()
    vektorler = [d["embedding"] for d in sorted(yanit.json()["data"], key=lambda d: d["index"])]
    return [[x / (math.sqrt(sum(y * y for y in v)) or 1) for x in v] for v in vektorler]


@lru_cache
def _derlem_gommeleri(model: str) -> list[list[float]]:
    # shortcut: derlem (14 parça) süreç belleğinde tutulur; yüzlerce belgede pgvector tablosuna taşınır.
    return _gomme([f"{p.baslik}\n{p.metin}" for p in _derlem()[0]])


def anlamsal_sira(sorgu: str) -> list[int]:
    """Tüm parçaların indeksleri, sorguyla kosinüs benzerliğine göre."""
    q = _gomme([sorgu])[0]
    benzerlik = [sum(a * b for a, b in zip(q, v)) for v in _derlem_gommeleri(get_settings().gomme_model)]
    return sorted(range(len(benzerlik)), key=lambda i: -benzerlik[i])


def rrf(siralar: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal Rank Fusion (Cormack vd., 2009): her listede sıra r için 1/(k + r) toplanır."""
    puan: dict[int, float] = {}
    for sira in siralar:
        for r, i in enumerate(sira, start=1):
            puan[i] = puan.get(i, 0.0) + 1 / (k + r)
    return sorted(puan, key=lambda i: -puan[i])


def ara(sorgu: str, k: int = 3, yontem: str | None = None) -> list[Parca]:
    """yontem: "bm25", "hibrit" ya da None (GOMME_MODEL ayarlıysa hibrit). Gömme servisi hata verirse BM25'e düşer."""
    parcalar = _derlem()[0]
    bm25 = bm25_sirasi(sorgu)
    if (yontem or ("hibrit" if get_settings().gomme_model else "bm25")) == "hibrit":
        try:
            # Anlamsal liste ilk 5 ile sınırlı: alakasız parçalar RRF'de puan toplamasın.
            return [parcalar[i] for i in rrf([bm25, anlamsal_sira(sorgu)[:5]])[:k]]
        except (httpx.HTTPError, KeyError) as e:
            log.warning("Gömme servisi çalışmadı, yalnızca BM25: %s", e)
    return [parcalar[i] for i in bm25[:k]]
