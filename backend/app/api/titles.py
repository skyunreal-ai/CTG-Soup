"""Title catalogue, unlock progress, equipping and reward claiming."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select

from app.api.auth import get_current_active_user
from app.models.database import NotificationType, TitleAward, UserRole, User, get_db
from app.services.notification_dispatch import notify_user
from app.services.titles import (
    is_title_unlocked,
    sync_user_titles,
    title_catalog,
    title_payload,
    titles_for_user,
)

router = APIRouter()


class EquipTitleInput(BaseModel):
    title_id: str | None = None


class ClaimTitleInput(BaseModel):
    title_id: str


@router.get("")
def list_titles(current_user: User = Depends(get_current_active_user), db: Session = Depends(get_db)):
    return titles_for_user(db, current_user)


@router.put("/equip")
def equip_title(
    data: EquipTitleInput,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    title_id = (data.title_id or "").strip() or None
    if title_id is None:
        current_user.equipped_title = None
        db.add(current_user)
        db.commit()
        return {"equipped": None}
    if title_payload(title_id) is None:
        raise HTTPException(status_code=404, detail="称号不存在")
    if not is_title_unlocked(db, current_user, title_id):
        raise HTTPException(status_code=403, detail="尚未解锁该称号")
    current_user.equipped_title = title_id
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    return {"equipped": title_payload(title_id)}


def _apply_reward(db: Session, user: User, awards: list[TitleAward]) -> tuple[int, int, list[str]]:
    catalog = {item["id"]: item for item in title_catalog()}
    exp_total = 0
    coin_total = 0
    names: list[str] = []
    now = datetime.utcnow()
    for award in awards:
        item = catalog.get(award.title_id)
        if not item or not item.get("exp_reward"):
            continue
        award.claimed_at = now
        user.points += int(item["exp_reward"])
        user.coins += int(item["coin_reward"])
        exp_total += int(item["exp_reward"])
        coin_total += int(item["coin_reward"])
        names.append(item["name"])
        db.add(award)
    db.add(user)
    return exp_total, coin_total, names


@router.post("/claim")
def claim_title_reward(
    data: ClaimTitleInput,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    award = db.exec(
        select(TitleAward).where(
            TitleAward.user_uid == current_user.uid,
            TitleAward.title_id == data.title_id,
        )
    ).first()
    if award is None:
        raise HTTPException(status_code=404, detail="尚未获得该称号")
    if award.claimed_at is not None:
        raise HTTPException(status_code=400, detail="该称号奖励已领取")
    exp, coins, names = _apply_reward(db, current_user, [award])
    if not names:
        raise HTTPException(status_code=400, detail="该称号没有可领取的奖励")
    notify_user(
        db,
        current_user,
        NotificationType.ACHIEVEMENT,
        "称号奖励已领取",
        f"「{names[0]}」奖励：+{exp} EXP，+{coins} 金币。",
        related_entity_type="title",
        send_email=False,
    )
    db.commit()
    sync_user_titles(db, current_user, notify=False)
    db.commit()
    db.refresh(current_user)
    return {"ok": True, "exp": exp, "coins": coins, "points": current_user.points, "balance": current_user.coins}


@router.post("/claim-all")
def claim_all_title_rewards(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db),
):
    awards = db.exec(
        select(TitleAward).where(
            TitleAward.user_uid == current_user.uid,
            TitleAward.claimed_at.is_(None),
        )
    ).all()
    exp, coins, names = _apply_reward(db, current_user, awards)
    if not names:
        return {"ok": True, "exp": 0, "coins": 0, "count": 0, "points": current_user.points, "balance": current_user.coins}
    notify_user(
        db,
        current_user,
        NotificationType.ACHIEVEMENT,
        f"领取了 {len(names)} 个称号奖励",
        f"共获得 +{exp} EXP，+{coins} 金币。",
        related_entity_type="title",
        send_email=False,
    )
    db.commit()
    sync_user_titles(db, current_user, notify=False)
    db.commit()
    db.refresh(current_user)
    return {"ok": True, "exp": exp, "coins": coins, "count": len(names), "points": current_user.points, "balance": current_user.coins}
