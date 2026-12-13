from datetime import datetime
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, status
from sqlmodel import Session, func, select

from app.api.auth import get_optional_current_user
from app.core.config import get_settings
from app.db import engine
from app.models.models import LtdaPage, User, UserRole
from app.services import ltda as ltda_service

router = APIRouter()
settings = get_settings()


def _page_dict(row: LtdaPage, with_html: bool = False) -> dict:
    data = {
        "slug": row.slug,
        "title": row.title,
        "section": row.section,
        "excerpt": row.excerpt,
        "author": row.author,
        "tags": [t for t in (row.tags or "").split(",") if t],
        "rating_stars": row.rating_stars,
        "rating_votes": row.rating_votes,
        "published": row.published,
        "source_url": row.source_url,
        "updated_at": row.updated_at.isoformat(timespec="seconds") + "Z" if row.updated_at else "",
    }
    if with_html:
        data["html_full"] = row.html_full
        data["html_reading"] = row.html_reading
    return data


def _require_admin(user: Optional[User], token: Optional[str]) -> None:
    if token and settings.LTDA_SYNC_TOKEN and token == settings.LTDA_SYNC_TOKEN:
        return
    if user and user.role in (UserRole.ADMIN, UserRole.ROOT):
        return
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="需要管理员权限")


@router.get("/overview")
def overview():
    # 概览不依赖 db，直接读配置与状态
    return {"settings": ltda_service.load_settings(), "status": ltda_service.load_status()}


@router.get("/pages")
def list_pages(
    section: str = Query("soup", pattern="^(soup|competition)$"),
    q: str = Query("", max_length=80),
    page: int = Query(1, ge=1),
    page_size: int = Query(24, ge=1, le=60),
):
    with Session(engine) as session:
        return _list(session, section, q, page, page_size)


def _list(db: Session, section: str, q: str, page: int, page_size: int) -> dict:
    cfg = ltda_service.load_settings()
    if section == "soup" and not cfg.get("soup_enabled", True):
        return {"items": [], "total": 0, "disabled": True, "settings": cfg}
    query = select(LtdaPage).where(LtdaPage.section == section, LtdaPage.published == True)  # noqa: E712
    if q:
        like = f"%{q}%"
        query = query.where((LtdaPage.title.ilike(like)) | (LtdaPage.tags.ilike(like)))
    total = db.exec(select(func.count()).select_from(query.subquery())).one()
    rows = db.exec(query.order_by(LtdaPage.slug).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [_page_dict(r) for r in rows], "total": total, "page": page, "page_size": page_size,
            "disabled": False, "settings": cfg}


@router.get("/pages/{slug}")
def get_page(slug: str):
    with Session(engine) as session:
        row = session.exec(select(LtdaPage).where(LtdaPage.slug == slug)).first()
        if not row or not row.published:
            raise HTTPException(status_code=404, detail="页面不存在")
        if row.section == "soup" and not ltda_service.load_settings().get("soup_enabled", True):
            raise HTTPException(status_code=404, detail="LTDA 海龟汤映射已关闭")
        return _page_dict(row, with_html=True)


@router.get("/recommend")
def recommend(limit: int = Query(4, ge=1, le=8)):
    cfg = ltda_service.load_settings()
    if not cfg.get("ranking_enabled"):
        return {"enabled": False, "items": []}
    with Session(engine) as session:
        rows = session.exec(
            select(LtdaPage)
            .where(LtdaPage.section == "soup", LtdaPage.published == True)  # noqa: E712
            .order_by(LtdaPage.rating_votes.desc(), LtdaPage.slug)
            .limit(limit)
        ).all()
    return {"enabled": True, "items": [_page_dict(r) for r in rows]}


# ---------------- 管理 ----------------

@router.get("/admin/overview")
def admin_overview(
    request: Request,
    user: Optional[User] = Depends(get_optional_current_user),
    x_ltda_token: Optional[str] = Header(default=None, alias="X-LTDA-Token"),
):
    _require_admin(user, x_ltda_token)
    with Session(engine) as session:
        counts = {}
        for section in ("soup", "competition"):
            counts[section] = session.exec(
                select(func.count()).select_from(LtdaPage).where(LtdaPage.section == section)
            ).one()
    return {"settings": ltda_service.load_settings(), "status": ltda_service.load_status(), "counts": counts}


@router.put("/admin/settings")
def admin_settings(
    payload: dict,
    user: Optional[User] = Depends(get_optional_current_user),
    x_ltda_token: Optional[str] = Header(default=None, alias="X-LTDA-Token"),
):
    _require_admin(user, x_ltda_token)
    allowed = {k: bool(v) for k, v in payload.items() if k in {"soup_enabled", "ranking_enabled"}}
    if not allowed:
        raise HTTPException(status_code=400, detail="没有可更新的字段")
    return {"ok": True, "settings": ltda_service.save_settings(allowed)}


@router.post("/admin/sync")
def admin_sync(
    background: BackgroundTasks,
    full: bool = Query(False),
    user: Optional[User] = Depends(get_optional_current_user),
    x_ltda_token: Optional[str] = Header(default=None, alias="X-LTDA-Token"),
):
    _require_admin(user, x_ltda_token)
    st = ltda_service.load_status()
    if st.get("state") == "running":
        return {"ok": False, "message": "已有同步任务在跑", "status": st}

    def _run():
        with Session(engine) as db:
            ltda_service.sync(db)

    background.add_task(_run)
    return {"ok": True, "message": "同步任务已启动"}


@router.get("/admin/pages")
def admin_pages(
    section: str = Query("competition", pattern="^(soup|competition)$"),
    q: str = Query("", max_length=80),
    page: int = Query(1, ge=1),
    page_size: int = Query(40, ge=1, le=100),
    user: Optional[User] = Depends(get_optional_current_user),
    x_ltda_token: Optional[str] = Header(default=None, alias="X-LTDA-Token"),
):
    _require_admin(user, x_ltda_token)
    with Session(engine) as session:
        query = select(LtdaPage).where(LtdaPage.section == section)
        if q:
            query = query.where(LtdaPage.title.ilike(f"%{q}%"))
        rows = session.exec(query.order_by(LtdaPage.slug).offset((page - 1) * page_size).limit(page_size)).all()
    return {"items": [_page_dict(r) for r in rows]}


@router.put("/admin/pages/{slug}/publish")
def admin_publish(
    slug: str,
    payload: dict,
    user: Optional[User] = Depends(get_optional_current_user),
    x_ltda_token: Optional[str] = Header(default=None, alias="X-LTDA-Token"),
):
    _require_admin(user, x_ltda_token)
    with Session(engine) as session:
        row = session.exec(select(LtdaPage).where(LtdaPage.slug == slug)).first()
        if not row:
            raise HTTPException(status_code=404, detail="页面不存在")
        row.published = bool(payload.get("published", True))
        row.updated_at = datetime.utcnow()
        published = row.published
        session.add(row)
        session.commit()
    return {"ok": True, "slug": slug, "published": published}
