
from typing import Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.schemas.schemas import BomComponentDecision
from app.config import get_db

router = APIRouter(prefix="/bom-component-decisions", tags=["bom-component-decisions"])
def _pick(row: dict[str, Any], *candidates: str) -> Any:
    for key in candidates:
        if key in row.keys():
            return row[key]
    return None

@router.get("/", response_model=list[BomComponentDecision])
def get_bom_component_decisions(
    limit: int = Query(100, ge=1, le=5000),
    db: Session = Depends(get_db),
) -> list[BomComponentDecision]:
    query = text(
        """
        SELECT *
        FROM A156475.bom_component_decisions
        WHERE ROWNUM <= :limit
        """
    )

    rows = db.execute(query, {"limit": limit}).mappings().all()

    result: list[BomComponentDecision] = []
    for row in rows:
        data = dict(row)
        result.append(
            BomComponentDecision(
                RECOMMENDATION_ACTION=_pick(
                    data,
                    "RECOMMENDATION_ACTION",
                    "recommendation_action",
                    "ACTION_RECOMMENDATION",
                    "recommended_action",
                ),
                BOM_ID=_pick(data, "BOM_ID", "bom_id"),
                SE_PN=_pick(data, "SE_PN", "se_pn"),
                CPN=_pick(data, "SE_PN","se_pn"),
                PRODUCT_LINE=_pick(data, "PRODUCT_LINE", "product_line"),
                SE_MAN=_pick(data, "SE_MAN", "se_man", "SE_MANUFACTURER", "se_manufacturer"),
                RECOMMENDATION=_pick(data, "RECOMMENDATION", "recommendation", "RECOMMENDATION_NOTE", "recommendation_note"),
                RATIONALE=_pick(data, "RATIONALE", "rationale"),
            )
        )

    return result

