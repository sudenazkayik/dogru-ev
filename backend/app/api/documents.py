"""Tapu / iskân belgesi yükleme (FR-07, Teknik doküman 12).

e-Devlet barkodlu belge doğrulamanın kurumlara açık bir API'si yoktur; barkod ve belge yönetici
tarafından e-Devlet "Belge Doğrulama" ekranında kontrol edilip onaylanır (POST /admin/documents/{id}).
Platform başkasına ait tapu kaydını kendi başına sorgulamaz; belgeyi her zaman mülk sahibi yükler.
"""

import uuid

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select

from app.api.common import MAX_BELGE, benim_mulkum, dosya_oku
from app.deps import DB, Ben
from app.models import Belge
from app.schemas import BelgeCikti
from app.storage import get_depo

router = APIRouter(prefix="/documents", tags=["Belge"])


@router.post("", response_model=BelgeCikti, status_code=status.HTTP_201_CREATED)
async def belge_yukle(
    db: DB,
    ben: Ben,
    mulk_id: int = Form(...),
    tur: str = Form(..., pattern="^(tapu|iskan)$"),
    barkod: str | None = Form(None, max_length=64),
    dosya: UploadFile = File(...),
) -> Belge:
    benim_mulkum(db, mulk_id, ben)
    veri = await dosya_oku(dosya, MAX_BELGE, {"application/pdf"})
    if not veri.startswith(b"%PDF"):
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Yalnızca PDF belge yüklenebilir.")
    yol = f"mulk/{mulk_id}/belge/{uuid.uuid4().hex}.pdf"
    get_depo().koy(yol, veri, "application/pdf")
    belge = Belge(mulk_id=mulk_id, tur=tur, barkod=barkod, depolama_yolu=yol)
    db.add(belge)
    db.commit()
    db.refresh(belge)
    return belge


@router.get("", response_model=list[BelgeCikti])
def belgelerim(mulk_id: int, db: DB, ben: Ben) -> list[Belge]:
    benim_mulkum(db, mulk_id, ben)
    return list(db.scalars(select(Belge).where(Belge.mulk_id == mulk_id).order_by(Belge.id)))
