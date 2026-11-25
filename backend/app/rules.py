"""İş kuralları. Saf fonksiyonlar; birim testleri tests/test_rules.py içinde."""

from decimal import Decimal

from fastapi import HTTPException

from app.config import get_settings

TEKLIF_GECISLERI: dict[str, dict[str, set[str]]] = {
    # rol -> mevcut durum -> gidilebilecek durumlar
    "satici": {
        "beklemede": {"goruldu", "kabul", "ret"},
        "goruldu": {"kabul", "ret"},
    },
    "alici": {
        "beklemede": {"geri_cekildi"},
        "goruldu": {"geri_cekildi"},
    },
}


def m2_ust_sinir(olculen_net: float) -> float:
    return olculen_net * (1 + get_settings().m2_tolerans)


def m2_kontrol(beyan_net: float, olculen_net: float | None) -> None:
    """Teknik doküman 5. bölüm: beyan, ölçülen alanı toleranstan fazla aşamaz (FR-04)."""
    if olculen_net is None:
        return
    ust_sinir = m2_ust_sinir(olculen_net)
    if beyan_net > ust_sinir + 1e-9:
        raise HTTPException(
            status_code=422,
            detail=f"Beyan ({beyan_net:g} m²) ölçülen alanı aşıyor. En fazla {ust_sinir:.1f} m² girebilirsiniz.",
        )


def brut_net_tutarli(brut: Decimal | float | None, net: Decimal | float | None) -> bool | None:
    """Belgedeki brüt alan ile ölçülen net alan oranı beklenen aralıkta mı? (Teknik doküman 12.)"""
    if not brut or not net:
        return None
    s = get_settings()
    oran = float(brut) / float(net)
    return s.brut_net_min_oran <= oran <= s.brut_net_max_oran


def teklif_gecisi_gecerli(rol: str, mevcut: str, yeni: str) -> bool:
    return yeni in TEKLIF_GECISLERI.get(rol, {}).get(mevcut, set())
