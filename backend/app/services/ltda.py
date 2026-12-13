"""LTDA（小乌龟侦探社）镜像：抓取、清洗、落库。"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import urljoin, urlparse

import bleach
import httpx
from bs4 import BeautifulSoup
from sqlmodel import Session, select

from app.models.models import LtdaPage

BASE = "https://ltda.wikidot.com"
UA = "CTG-LTDA-Mirror/1.0 (+https://ctg.071572.xyz; contact: site owner)"
STATE_DIR = Path(os.getenv("LTDA_STATE_DIR", "/www/wwwroot/ctg-deploy/shared"))
SETTINGS_FILE = STATE_DIR / "ltda-settings.json"
STATUS_FILE = STATE_DIR / "ltda-sync.json"

COMPETITION_SLUGS = [
    "competition", "2026xjb", "2025csb", "2026wxb", "2026wtb", "2026wxbtls",
    "scsk", "scskzp", "5o", "ltda-competition-rules-v1-0",
]

ALLOWED_TAGS = [
    "p", "br", "strong", "b", "em", "i", "u", "s", "del", "ins", "sub", "sup",
    "blockquote", "h1", "h2", "h3", "h4", "h5", "ul", "ol", "li",
    "a", "img", "table", "thead", "tbody", "tfoot", "tr", "th", "td", "caption",
    "hr", "span", "div", "pre", "code", "details", "summary", "figure", "figcaption",
    "colgroup", "col",
]
ALLOWED_ATTRS = {
    "*": ["class"],
    "a": ["href", "title", "target", "rel"],
    "img": ["src", "alt", "title", "width", "height", "loading"],
    "td": ["colspan", "rowspan"], "th": ["colspan", "rowspan"],
    "col": ["span"], "colgroup": ["span"],
}

DROP_SELECTORS = [
    "script", "style", "iframe", "form", "input", "button", "noscript",
    ".page-rate-widget-box", ".creditRate", ".creditButton", "#u-credit-view",
    ".page-tags", ".page-info", ".page-options-bottom", ".page-options-top",
    ".wd-ad", ".ad-container", ".footer", ".license-area", "#navi-bar",
    ".interwiki-rate-block", ".rateBox",
    ".rating-output", ".page-rate-widget", ".rate", ".page-rate-list-pages-start",
    ".start-rate-verify", ".rate-points", ".error-block",
]


def load_settings() -> dict:
    try:
        data = json.loads(SETTINGS_FILE.read_text("utf-8"))
        if isinstance(data, dict):
            return {"soup_enabled": True, "ranking_enabled": False, "updated_at": "", **data}
    except Exception:
        pass
    return {"soup_enabled": True, "ranking_enabled": False, "updated_at": ""}


def save_settings(data: dict) -> dict:
    current = load_settings()
    current.update({k: v for k, v in data.items() if k in {"soup_enabled", "ranking_enabled"}})
    current["updated_at"] = datetime.utcnow().isoformat(timespec="seconds") + "Z"
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(current, ensure_ascii=False, indent=2), "utf-8")
    tmp.replace(SETTINGS_FILE)
    return current


def load_status() -> dict:
    try:
        return json.loads(STATUS_FILE.read_text("utf-8"))
    except Exception:
        return {"state": "idle", "started_at": "", "finished_at": "", "total": 0, "done": 0, "added": 0, "updated": 0, "failed": 0, "message": ""}


def _write_status(**kw) -> None:
    data = load_status()
    data.update(kw)
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    tmp = STATUS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
    tmp.replace(STATUS_FILE)


def _norm_slug(url: str) -> Optional[str]:
    path = urlparse(url).path.strip("/")
    if not path or "/" in path:
        return None
    if path.startswith(("system:", "nav:", "component:", "forum:", "admin:", "_")):
        return None
    return path.lower()


def fetch(client: httpx.Client, url: str) -> Optional[str]:
    try:
        r = client.get(url, follow_redirects=True, timeout=25)
        if r.status_code != 200:
            return None
        return r.text
    except Exception:
        return None


def soup_slugs_from_sitemap(client: httpx.Client) -> list[str]:
    """从 sitemap 取 soup-000 ~ soup-999 里真实存在的页面。"""
    slugs: set[str] = set()
    text = fetch(client, f"{BASE}/sitemap.xml") or ""
    locs = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text)
    # sitemap index：再拉一层
    if locs and all(x.endswith(".xml") for x in locs[:3]):
        for sub in locs[:20]:
            sub_text = fetch(client, sub) or ""
            locs.extend(re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", sub_text))
    for loc in locs:
        m = re.search(r"/soup-(\d{3})$", loc)
        if m:
            slugs.add(f"soup-{m.group(1)}")
    return sorted(slugs)


def _pick_author(content: BeautifulSoup, text: str) -> str:
    # 优先匹配正文里的“作者：xxx”
    for strong in content.find_all(["strong", "b"]):
        label = strong.get_text(" ", strip=True)
        if "作者" in label:
            nxt = strong.next_sibling
            while nxt is not None:
                val = nxt.get_text(" ", strip=True) if hasattr(nxt, "get_text") else str(nxt).strip()
                if val:
                    return re.sub(r"\s+", "", val)[:40].strip(" 　:：-—")
                nxt = nxt.next_sibling
    for pat in (r"作者\s*[:：]\s*([^\s<]{1,40})", r"by\s+([A-Za-z0-9_\-\u4e00-\u9fa5]{1,30})"):
        m = re.search(pat, text)
        if m:
            return m.group(1).strip(" 　-—")
    return ""


def _rating(soup: BeautifulSoup, content: BeautifulSoup) -> tuple[Optional[float], int]:
    """源站评分 iframe 不暴露平均星级；列表模块里可能带“4.2分”文本，可取则取。"""
    stars: Optional[float] = None
    for el in soup.select(".page-rate-list-pages-start"):
        txt = el.get_text(" ", strip=True)
        m = re.match(r"^([0-5](?:\.\d+)?)$", txt)
        if m:
            stars = float(m.group(1))
            break
    text = content.get_text(" ", strip=True)
    votes = 0
    for pat in (r"(\d{1,5})\s*人已评", r"\[(\d{1,5})\s*人", r"(\d{1,5})\s*人评分"):
        m = re.search(pat, text)
        if m:
            votes = int(m.group(1)); break
    if not votes:
        area = soup.select_one("#who-rated-page-area")
        if area:
            votes = len({a.get("href", "") for a in area.select('a[href*="user:info"]')})
    if stars is not None and not (0 <= stars <= 5):
        stars = None
    return stars, votes



JUNK_RE = re.compile(r"注意：如果你是作者|点击评分|关闭评分|显示评分|隐藏评分|常见问题|syntax error near")


def strip_junk(fragment: str) -> str:
    """去掉源站评分模块/坏模板留下的说明性噪音节点。"""
    soup = BeautifulSoup(fragment, "html.parser")
    for el in soup.find_all(["p", "div", "span", "li"]):
        try:
            text = el.get_text(" ", strip=True)
        except Exception:
            continue
        if text and len(text) < 160 and JUNK_RE.search(text):
            el.decompose()
    return str(soup)


def parse_page(html: str, slug: str) -> Optional[dict]:
    soup = BeautifulSoup(html, "html.parser")
    content = soup.select_one("#page-content") or soup.select_one("#main-content")
    if not content:
        return None
    stars, voters = _rating(soup, content)
    for sel in DROP_SELECTORS:
        for node in content.select(sel):
            node.decompose()

    title_el = soup.select_one("#page-title")
    title = (title_el.get_text(" ", strip=True) if title_el else "") or slug
    tags = [a.get_text(strip=True) for a in soup.select(".page-tags a")]
    text_probe = content.get_text("\n", strip=True)
    author = _pick_author(content, text_probe[:4000])

    # 链接改写：站内 -> /ltda/<slug>；其余保留绝对地址
    for a in content.find_all("a", href=True):
        href = a["href"].strip()
        if href.startswith(("#", "javascript:", "mailto:")):
            if href.startswith("javascript:"):
                a.unwrap()
            continue
        absolute = urljoin(BASE + "/", href)
        host = urlparse(absolute).netloc.lower()
        target = _norm_slug(absolute) if host.endswith("wikidot.com") else None
        if host == "ltda.wikidot.com" and target:
            a["href"] = f"/ltda/{target}"
            a.attrs.pop("target", None)
        elif host == "ltda.wikidot.com":
            a["href"] = absolute
        else:
            a["href"] = absolute
            a["target"] = "_blank"
            a["rel"] = "noopener noreferrer"

    for img in content.find_all("img"):
        src = img.get("src") or ""
        if src and not src.startswith("data:"):
            img["src"] = urljoin(BASE + "/", src).replace("http://ltdasb.wikidot.com", "https://ltdasb.wikidot.com")
        img["loading"] = "lazy"

    raw_html = str(content)
    clean = bleach.clean(raw_html, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRS,
                         protocols=["http", "https", "mailto"], strip=True)
    clean = clean.replace("<script", "&lt;script").replace("</script", "&lt;/script")
    clean = strip_junk(clean)

    # 阅读模式：只保留标题/段落/引用/列表/图片/代码
    rs = BeautifulSoup(clean, "html.parser")
    parts: list[str] = []
    for el in rs.find_all(["h2", "h3", "h4", "p", "blockquote", "li", "img", "hr", "pre"]):
        if el.name == "li" and el.find_parent(["ul", "ol"]) is None:
            continue
        txt = el.get_text(" ", strip=True)
        if el.name in {"p", "blockquote"} and len(txt) < 2 and not el.find("img"):
            continue
        parts.append(str(el))
    reading = "<div class=\"ltda-reading\">" + "".join(parts) + "</div>"

    plain = BeautifulSoup(clean, "html.parser").get_text(" ", strip=True)
    plain = re.sub(r"syntax error near.{0,160}", " ", plain)
    for junk in ("+ 点击评分", "- 关闭评分", "+ 显示评分", "- 隐藏评分", "常见问题", "点击评分", "关闭评分"):
        plain = plain.replace(junk, " ")
    plain = re.sub(r"注意：如果你是作者.{0,60}", " ", plain)
    excerpt = re.sub(r"^[分\s+\-－—]+", "", re.sub(r"\s+", " ", plain).strip())[:180]

    return {
        "slug": slug,
        "title": title[:300],
        "html_full": clean,
        "html_reading": reading,
        "excerpt": excerpt,
        "author": author[:120],
        "tags": ",".join(tags)[:500],
        "rating_stars": stars,
        "rating_votes": voters,
        "content_hash": hashlib.sha256(clean.encode("utf-8")).hexdigest(),
    }


def upsert_page(db: Session, data: dict, section: str) -> str:
    row = db.exec(select(LtdaPage).where(LtdaPage.slug == data["slug"])).first()
    now = datetime.utcnow()
    if row is None:
        row = LtdaPage(section=section, source_url=f"{BASE}/{data['slug']}", **data)
        row.fetched_at = now
        row.updated_at = now
        db.add(row)
        db.commit()
        return "added"
    changed = row.content_hash != data["content_hash"]
    for key, value in data.items():
        setattr(row, key, value)
    row.section = section
    row.source_url = f"{BASE}/{data['slug']}"
    row.fetched_at = now
    if changed:
        row.updated_at = now
        db.add(row)
        db.commit()
        return "updated"
    db.add(row)
    db.commit()
    return "same"


def sync(db: Session, limit: Optional[int] = None, only: Optional[Iterable[str]] = None) -> dict:
    started = datetime.utcnow()
    _write_status(state="running", started_at=started.isoformat(timespec="seconds") + "Z",
                  finished_at="", total=0, done=0, added=0, updated=0, failed=0, message="准备中")
    stats = {"added": 0, "updated": 0, "same": 0, "failed": 0}
    headers = {"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"}
    with httpx.Client(headers=headers) as client:
        slugs = list(only) if only else soup_slugs_from_sitemap(client)
        if limit:
            slugs = slugs[:limit]
        targets = [(s, "soup") for s in slugs] + [(s, "competition") for s in COMPETITION_SLUGS if s not in slugs]
        _write_status(total=len(targets))
        for idx, (slug, section) in enumerate(targets, start=1):
            try:
                html = fetch(client, f"{BASE}/{slug}")
                if not html:
                    stats["failed"] += 1
                else:
                    parsed = parse_page(html, slug)
                    if parsed:
                        result = upsert_page(db, parsed, section)
                        stats[result] = stats.get(result, 0) + 1
                    else:
                        stats["failed"] += 1
            except Exception:
                db.rollback()
                stats["failed"] += 1
            _write_status(done=idx, added=stats["added"], updated=stats["updated"], failed=stats["failed"])
            time.sleep(0.15)
    finished = datetime.utcnow()
    message = f"新增 {stats['added']}，更新 {stats['updated']}，失败 {stats['failed']}"
    _write_status(state="done", finished_at=finished.isoformat(timespec="seconds") + "Z", message=message)
    return {"ok": True, **stats, "total": len(targets), "message": message}
