"""Level titles, achievement titles, awarding and notifications."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, select
from sqlmodel import Session

from app.models.database import (
    Comment,
    CompetitionEntry,
    Favorite,
    Follow,
    Like,
    LikeTargetType,
    NotificationType,
    Post,
    Rating,
    Soup,
    TitleAward,
    User,
)
from app.services.levels import level_progress
from app.services.notification_dispatch import notify_user

LEVEL_TITLES = (
    (0, "见习侦探", "刚踏进汤馆的新人", "🕵️", "slate"),
    (3, "线索收藏家", "开始把细节记在小本子上", "🗂️", "slate"),
    (5, "推理学徒", "开始摸清线索的门道", "🔍", "blue"),
    (8, "汤馆新人", "已经能独立喝完一碗", "🥄", "cyan"),
    (10, "汤馆常客", "一周不喝汤就难受", "🥣", "teal"),
    (15, "解谜熟手", "套路见得多，反应也快", "🧠", "cyan"),
    (20, "解谜好手", "能从细节里嗅出真相", "🧩", "indigo"),
    (25, "案卷整理员", "别人的谜面，你的档案", "🗃️", "violet"),
    (30, "资深侦探", "档案柜里全是案卷", "📚", "violet"),
    (35, "汤馆骨干", "新人遇到你会先问一句", "🛠️", "blue"),
    (40, "汤界名宿", "名字本身就是招牌", "🏅", "amber"),
    (50, "传奇侦探", "传说级的存在", "👑", "gold"),
    (60, "汤吧守望者", "看着一代代侦探成长", "🗼", "gold"),
    (70, "汤吧传说", "被写进汤吧编年史", "🔥", "red"),
    (85, "永夜侦探", "深夜的汤馆永远为你亮灯", "🌙", "indigo"),
    (100, "汤吧之神", "汤吧的最高处", "🌌", "red"),
)

ACHIEVEMENTS = (
    # —— 公开成就：条件直接可见 ——
    ("ach-first-soup", "第一碗汤", "发布 1 碗海龟汤", "🥣", "teal", "soups", 1, "public", ""),
    ("ach-soup-3", "三碗下肚", "发布 3 碗海龟汤", "🍜", "cyan", "soups", 3, "public", ""),
    ("ach-soup-10", "十碗不腻", "发布 10 碗海龟汤", "🍲", "blue", "soups", 10, "public", ""),
    ("ach-soup-25", "汤馆常驻", "发布 25 碗海龟汤", "🍵", "teal", "soups", 25, "public", ""),
    ("ach-soup-50", "汤馆主厨", "发布 50 碗海龟汤", "🏮", "amber", "soups", 50, "public", ""),
    ("ach-soup-100", "百汤成书", "发布 100 碗海龟汤", "📖", "violet", "soups", 100, "public", ""),
    ("ach-first-post", "初次执笔", "发布 1 篇帖子", "✏️", "slate", "posts", 1, "public", ""),
    ("ach-post-5", "笔耕不辍", "发布 5 篇帖子", "📝", "indigo", "posts", 5, "public", ""),
    ("ach-post-10", "专栏作者", "发布 10 篇帖子", "📰", "blue", "posts", 10, "public", ""),
    ("ach-post-25", "汤吧笔杆", "发布 25 篇帖子", "🖋️", "violet", "posts", 25, "public", ""),
    ("ach-post-50", "著作等身", "发布 50 篇帖子", "📚", "gold", "posts", 50, "public", ""),
    ("ach-first-comment", "初次发声", "留下第 1 条评论", "💬", "slate", "comments", 1, "public", ""),
    ("ach-comment-10", "讨论区新人", "累计评论 10 条", "🗨️", "cyan", "comments", 10, "public", ""),
    ("ach-comment-50", "场场不落", "累计评论 50 条", "🗣️", "indigo", "comments", 50, "public", ""),
    ("ach-comment-100", "百楼常客", "累计评论 100 条", "🏢", "blue", "comments", 100, "public", ""),
    ("ach-comment-200", "常驻讨论区", "累计评论 200 条", "🎙️", "violet", "comments", 200, "public", ""),
    ("ach-comment-500", "评论区支柱", "累计评论 500 条", "📣", "amber", "comments", 500, "public", ""),
    ("ach-likes-10", "有人点赞", "内容累计收获 10 个赞", "👍", "slate", "likes", 10, "public", ""),
    ("ach-likes-50", "小有名气", "内容累计收获 50 个赞", "🌟", "blue", "likes", 50, "public", ""),
    ("ach-likes-100", "百赞达人", "内容累计收获 100 个赞", "✨", "cyan", "likes", 100, "public", ""),
    ("ach-likes-500", "众星捧月", "内容累计收获 500 个赞", "💫", "indigo", "likes", 500, "public", ""),
    ("ach-likes-1000", "千赞成就", "内容累计收获 1000 个赞", "🌠", "violet", "likes", 1000, "public", ""),
    ("ach-likes-2000", "万人空巷", "内容累计收获 2000 个赞", "💥", "red", "likes", 2000, "public", ""),
    ("ach-likes-5000", "顶流侦探", "内容累计收获 5000 个赞", "👑", "gold", "likes", 5000, "public", ""),
    ("ach-rater-1", "第一口", "给 1 碗汤打过分", "⭐", "slate", "ratings", 1, "public", ""),
    ("ach-rater-10", "品鉴新人", "给 10 碗汤打过分", "🌠", "cyan", "ratings", 10, "public", ""),
    ("ach-rater-50", "资深品鉴", "给 50 碗汤打过分", "🧾", "violet", "ratings", 50, "public", ""),
    ("ach-rater-100", "百汤品鉴师", "给 100 碗汤打过分", "🏅", "amber", "ratings", 100, "public", ""),
    ("ach-streak-3", "三日之约", "连续签到 3 天", "📆", "teal", "streak", 3, "public", ""),
    ("ach-streak-7", "七日不断", "连续签到 7 天", "📅", "teal", "streak", 7, "public", ""),
    ("ach-streak-14", "半月坚持", "连续签到 14 天", "🗓️", "cyan", "streak", 14, "public", ""),
    ("ach-streak-30", "月度常客", "连续签到 30 天", "🗓️", "violet", "streak", 30, "public", ""),
    ("ach-streak-60", "两月不辍", "连续签到 60 天", "⏳", "indigo", "streak", 60, "public", ""),
    ("ach-streak-100", "百日签到", "连续签到 100 天", "💯", "gold", "streak", 100, "public", ""),
    ("ach-competitor-1", "初登赛场", "参加 1 次比赛", "🎯", "blue", "competitions", 1, "public", ""),
    ("ach-competitor-3", "三战赛场", "参加 3 次比赛", "🏆", "amber", "competitions", 3, "public", ""),
    ("ach-competitor-5", "赛场老手", "参加 5 次比赛", "🥇", "gold", "competitions", 5, "public", ""),
    ("ach-competitor-10", "竞赛传奇", "参加 10 次比赛", "🏅", "red", "competitions", 10, "public", ""),
    ("ach-followers-1", "第一位粉丝", "拥有 1 位关注者", "🫂", "slate", "followers", 1, "public", ""),
    ("ach-followers-10", "一呼十应", "拥有 10 位关注者", "👥", "cyan", "followers", 10, "public", ""),
    ("ach-followers-50", "小圈子中心", "拥有 50 位关注者", "🌐", "blue", "followers", 50, "public", ""),
    ("ach-followers-100", "百人关注", "拥有 100 位关注者", "📡", "violet", "followers", 100, "public", ""),
    ("ach-favorites-1", "被收藏了", "内容被收藏 1 次", "🔖", "slate", "favorites", 1, "public", ""),
    ("ach-favorites-10", "被收藏家", "内容被收藏 10 次", "📚", "amber", "favorites", 10, "public", ""),
    ("ach-favorites-50", "收藏常客", "内容被收藏 50 次", "🗃️", "violet", "favorites", 50, "public", ""),
    ("ach-veteran-7", "一周侦探", "注册满 7 天", "🌱", "green", "days", 7, "public", ""),
    ("ach-veteran-30", "满月侦探", "注册满 30 天", "🌱", "green", "days", 30, "public", ""),
    ("ach-veteran-100", "百日侦探", "注册满 100 天", "🌿", "teal", "days", 100, "public", ""),
    ("ach-veteran-365", "一周年", "注册满 365 天", "🎖️", "red", "days", 365, "public", ""),
    ("ach-veteran-730", "两年同行", "注册满 730 天", "🕰️", "gold", "days", 730, "public", ""),
    # —— 隐藏成就：partial 只给模糊提示，full 完全隐藏 ——
    ("ach-hidden-13", "夜半十三", "13，有人说这不是个吉利的数字", "🌘", "indigo", "soups", 13, "partial", "13，有人说这不是个吉利的数字"),
    ("ach-hidden-42", "宇宙答案", "生命、宇宙以及一切的答案", "🌌", "violet", "soups", 42, "partial", "生命、宇宙以及一切的答案"),
    ("ach-hidden-77", "七七之谜", "重复的数字里往往藏着秘密", "🔢", "cyan", "comments", 77, "partial", "重复的数字里往往藏着秘密"),
    ("ach-hidden-233", "笑口常开", "有人在屏幕后面笑出了声", "😄", "teal", "posts", 23, "partial", "有人在屏幕后面笑出了声"),
    ("ach-hidden-404", "失踪的页面", "", "🚪", "slate", "ratings", 404, "full", ""),
    ("ach-hidden-666", "恶魔之赞", "差一点就是那个数字了", "😈", "red", "likes", 666, "partial", "差一点就是那个数字了"),
    ("ach-hidden-777", "幸运三连", "三个一样的数字", "🍀", "green", "favorites", 77, "partial", "三个一样的数字"),
    ("ach-hidden-888", "发财数字", "很吉利的数字，但不止是吉利", "🧧", "amber", "followers", 88, "partial", "很吉利的数字，但不止是吉利"),
    ("ach-hidden-1024", "程序员之数", "", "💻", "indigo", "comments", 1024, "full", ""),
    ("ach-hidden-3650", "十年一梦", "", "🕯️", "gold", "days", 3650, "full", ""),
    # 简单隐藏
    ("ach-hidden-2", "双份快乐", "再来一碗", "🥢", "teal", "soups", 2, "partial", "再来一碗"),
    ("ach-hidden-3words", "三言两语", "话说一半，也算开口", "💭", "cyan", "comments", 3, "partial", "话说一半，也算开口"),
    ("ach-hidden-second", "第二意见", "再看一眼", "👀", "slate", "ratings", 2, "partial", "再看一眼"),
    ("ach-hidden-tomorrow", "明天见", "今天之后，还会来吗", "🌤️", "teal", "streak", 2, "partial", "今天之后，还会来吗"),
    ("ach-hidden-five", "五个赞", "不止一只手", "🖐️", "blue", "likes", 5, "partial", "不止一只手"),
    ("ach-hidden-3days", "三日新人", "刚来三天", "🐣", "green", "days", 3, "partial", "刚来三天"),
    # 困难隐藏
    ("ach-hidden-200soups", "汤海", "", "🌊", "blue", "soups", 200, "full", ""),
    ("ach-hidden-2000comments", "人形打字机", "", "⌨️", "violet", "comments", 2000, "full", ""),
    ("ach-hidden-10000likes", "传奇流量", "", "📈", "red", "likes", 10000, "full", ""),
    ("ach-hidden-365streak", "一年不断", "", "🕯️", "gold", "streak", 365, "full", ""),
    ("ach-hidden-20comps", "赛场常青树", "", "🌳", "green", "competitions", 20, "full", ""),
    ("ach-hidden-500followers", "五百听众", "", "🎧", "indigo", "followers", 500, "full", ""),
    # 纪念意义隐藏
    ("ach-hidden-88", "发发汤", "两个发", "🧧", "red", "soups", 88, "partial", "两个发"),
    ("ach-hidden-520", "我爱你", "一个很有名的数字", "💌", "rose", "comments", 520, "partial", "一个很有名的数字"),
    ("ach-hidden-1314", "一生一世", "一生一世", "💞", "rose", "likes", 1314, "partial", "一生一世"),
    ("ach-hidden-99streak", "长长久久", "久久", "🕰️", "amber", "streak", 99, "partial", "久久"),
    ("ach-hidden-1000days", "千日同行", "", "🏛️", "amber", "days", 1000, "full", ""),
)

MANUAL_AWARDS = (
    ("medal-contributor", "社区贡献奖", "由管理员评选：持续发布高质量海龟汤，或长期帮助新人解答", "🏅", "gold"),
    ("medal-guardian", "秩序守护者", "由管理员授予：积极举报违规内容、维护社区秩序", "🛡️", "blue"),
    ("medal-event", "活动纪念章", "由管理员发放：参与站方举办的限定活动", "🎪", "violet"),
    ("medal-founder", "元老纪念章", "由管理员授予：站点早期建设者与长期支持者", "🏛️", "amber"),
    ("medal-annual", "年度优秀侦探", "由管理员评选：年度综合表现突出（创作、互动、社区贡献）", "🏆", "red"),
    ("medal-creative", "脑洞大师", "由管理员评选：谜面创意突出、解法巧妙的汤", "💡", "cyan"),
    ("medal-helpful", "热心助人", "由管理员授予：常驻评论区帮助他人推理", "🤝", "teal"),
    ("medal-judge", "赛事评委", "由管理员授予：参与赛事评审或组织工作", "⚖️", "indigo"),
    ("medal-pioneer", "开拓者", "由管理员授予：参与站点新功能内测并给出有效反馈", "🚀", "blue"),
    ("medal-lifetime", "终身成就奖", "由管理员授予：对社区有长期、不可替代的贡献", "🌟", "gold"),
)


def _count(db: Session, model, *conditions) -> int:
    statement = select(func.count()).select_from(model)
    for condition in conditions:
        statement = statement.where(condition)
    return int(db.execute(statement).scalar_one() or 0)


def user_stats(db: Session, user: User) -> dict[str, int]:
    uid = user.uid
    soups = _count(db, Soup, Soup.author_uid == uid)
    posts = _count(db, Post, Post.author_uid == uid)
    comments = _count(db, Comment, Comment.author_uid == uid)
    soup_ids = select(Soup.id).where(Soup.author_uid == uid)
    post_ids = select(Post.id).where(Post.author_uid == uid)
    comment_ids = select(Comment.id).where(Comment.author_uid == uid)
    likes = 0
    for target_type, ids in (
        (LikeTargetType.SOUP, soup_ids),
        (LikeTargetType.POST, post_ids),
        (LikeTargetType.COMMENT, comment_ids),
    ):
        likes += _count(db, Like, Like.target_type == target_type, Like.target_id.in_(ids))
    ratings = _count(db, Rating, Rating.user_uid == uid)
    competitions = _count(db, CompetitionEntry, CompetitionEntry.author_uid == uid)
    followers = _count(db, Follow, Follow.followed_uid == uid)
    favorites = _count(db, Favorite, Favorite.user_uid == uid)
    days = max((datetime.utcnow() - user.created_at).days, 0) if user.created_at else 0
    return {
        "soups": soups,
        "posts": posts,
        "comments": comments,
        "likes": likes,
        "ratings": ratings,
        "competitions": competitions,
        "followers": followers,
        "favorites": favorites,
        "streak": int(user.consecutive_signin_days or 0),
        "days": days,
    }


RARITY_REWARDS = {
    "common": (20, 10),
    "rare": (50, 30),
    "epic": (120, 80),
    "legendary": (300, 200),
}

HIDDEN_RARITY = {
    "ach-hidden-13": "rare",
    "ach-hidden-42": "rare",
    "ach-hidden-77": "rare",
    "ach-hidden-233": "rare",
    "ach-hidden-404": "legendary",
    "ach-hidden-666": "epic",
    "ach-hidden-777": "epic",
    "ach-hidden-888": "epic",
    "ach-hidden-1024": "legendary",
    "ach-hidden-3650": "legendary",
    "ach-hidden-2": "rare",
    "ach-hidden-3words": "rare",
    "ach-hidden-second": "rare",
    "ach-hidden-tomorrow": "rare",
    "ach-hidden-five": "rare",
    "ach-hidden-3days": "rare",
    "ach-hidden-200soups": "legendary",
    "ach-hidden-2000comments": "legendary",
    "ach-hidden-10000likes": "legendary",
    "ach-hidden-365streak": "legendary",
    "ach-hidden-20comps": "legendary",
    "ach-hidden-500followers": "legendary",
    "ach-hidden-88": "epic",
    "ach-hidden-520": "epic",
    "ach-hidden-1314": "epic",
    "ach-hidden-99streak": "epic",
    "ach-hidden-1000days": "legendary",
}


def rarity_for(item: dict) -> str:
    if item.get("grant") == "manual":
        return "legendary"
    if item["kind"] == "level":
        return "common"
    if item.get("visibility") != "public":
        return HIDDEN_RARITY.get(item["id"], "rare")
    limits = {
        "soups": (2, 10, 50),
        "posts": (1, 10, 25),
        "comments": (3, 50, 200),
        "likes": (10, 100, 1000),
        "ratings": (2, 10, 50),
        "streak": (3, 30, 100),
        "competitions": (1, 3, 5),
        "followers": (1, 10, 50),
        "favorites": (1, 10, 50),
        "days": (7, 30, 365),
    }
    common_max, rare_max, epic_max = limits.get(item.get("stat", ""), (1, 10, 50))
    target = int(item.get("target") or 1)
    if target <= common_max:
        return "common"
    if target <= rare_max:
        return "rare"
    if target <= epic_max:
        return "epic"
    return "legendary"


def condition_text(stat: str, target: int) -> str:
    labels = {
        "soups": "发布 {n} 碗海龟汤",
        "posts": "发布 {n} 篇帖子",
        "comments": "累计评论 {n} 条",
        "likes": "内容累计收获 {n} 个赞",
        "ratings": "给 {n} 碗汤打分",
        "competitions": "参加 {n} 次比赛",
        "followers": "拥有 {n} 位关注者",
        "favorites": "内容被收藏 {n} 次",
        "streak": "连续签到 {n} 天",
        "days": "注册满 {n} 天",
        "level": "达到 Lv.{n}",
    }
    return labels.get(stat, f"达成 {target} 次").format(n=target)


def title_catalog() -> list[dict]:
    """Raw catalog: always contains the real name/condition (used for awarding and owned titles)."""
    entries = [
        {
            "id": f"level-{threshold}",
            "kind": "level",
            "name": name,
            "description": desc,
            "icon": icon,
            "color": color,
            "requirement": f"达到 Lv.{threshold}",
            "target": threshold,
            "stat": "level",
            "visibility": "public",
            "hidden": "none",
            "hint": "",
        }
        for threshold, name, desc, icon, color in LEVEL_TITLES
    ]
    entries += [
        {
            "id": key,
            "kind": "achievement",
            "name": name,
            "description": desc,
            "icon": icon,
            "color": color,
            "requirement": desc,
            "target": target,
            "stat": stat,
            "visibility": visibility,
            "hidden": "none" if visibility == "public" else visibility,
            "hint": hint,
        }
        for key, name, desc, icon, color, stat, target, visibility, hint in ACHIEVEMENTS
    ]
    entries += [
        {
            "id": key,
            "kind": "achievement",
            "name": name,
            "description": condition,
            "icon": icon,
            "color": color,
            "requirement": condition,
            "condition": condition,
            "target": 0,
            "stat": "manual",
            "visibility": "public",
            "hidden": "none",
            "hint": "",
            "grant": "manual",
            "category": "medal",
            "category_label": "纪念章",
        }
        for key, name, condition, icon, color in MANUAL_AWARDS
    ]
    category_map = {
        "soups": ("creation", "创作"),
        "posts": ("creation", "创作"),
        "comments": ("interaction", "互动"),
        "likes": ("interaction", "互动"),
        "ratings": ("interaction", "互动"),
        "competitions": ("community", "社区"),
        "followers": ("community", "社区"),
        "favorites": ("community", "社区"),
        "streak": ("persistence", "坚持"),
        "days": ("persistence", "坚持"),
    }
    for item in entries:
        item.setdefault("grant", "auto")
        if item["kind"] == "level":
            item["condition"] = f"达到 Lv.{item['target']}"
        elif item["visibility"] != "public":
            item["condition"] = condition_text(item["stat"], int(item["target"] or 1))
        else:
            item["condition"] = item["description"]
        item["rarity"] = rarity_for(item)
        if item["kind"] == "level":
            item["exp_reward"], item["coin_reward"] = 0, 0
        else:
            item["exp_reward"], item["coin_reward"] = RARITY_REWARDS[item["rarity"]]
        if item["kind"] == "level":
            item["category"], item["category_label"] = "level", "等级"
        elif item.get("grant") == "manual":
            pass
        elif item["visibility"] != "public":
            item["category"], item["category_label"] = "secret", "隐藏"
        else:
            item["category"], item["category_label"] = category_map.get(item["stat"], ("other", "其他"))
    return entries


def mask_locked(entry: dict, unlocked: bool) -> dict:
    """Hide all or part of a locked secret achievement."""
    visibility = entry.get("visibility", "public")
    if unlocked or visibility == "public":
        return entry
    masked = dict(entry)
    if visibility == "partial":
        masked.update(
            name="神秘成就",
            icon="❓",
            color="slate",
            description=entry.get("hint") or "条件未知，先猜猜看",
            requirement="???",
            condition="???",
            target=None,
            progress=None,
            hidden="partial",
        )
    else:
        masked.update(
            name="隐藏成就",
            icon="🔒",
            color="slate",
            description="解锁后揭晓",
            requirement="???",
            target=None,
            progress=None,
            hidden="full",
        )
    return masked


def title_payload(title_id: str | None) -> dict | None:
    if not title_id:
        return None
    for item in title_catalog():
        if item["id"] == title_id:
            return {key: item[key] for key in ("id", "kind", "name", "icon", "color")}
    return None


def titles_for_user(db: Session, user: User, *, include_hidden: bool = False) -> dict:
    stats = user_stats(db, user)
    stats["level"] = level_progress(user.points).level
    award_rows = db.execute(
        select(TitleAward.title_id, TitleAward.claimed_at).where(TitleAward.user_uid == user.uid)
    ).all()
    award_map = {title_id: claimed_at for title_id, claimed_at in award_rows}
    awarded_ids = set(award_map)
    items = []
    for item in title_catalog():
        if item.get("grant") == "manual":
            items.append({**item, "unlocked": item["id"] in awarded_ids, "claimed": award_map.get(item["id"]) is not None, "progress": None, "target": None})
            continue
        value = int(stats.get(item["stat"], 0) or 0)
        target = int(item["target"] or 1)
        unlocked = value >= target
        entry = {**item, "unlocked": unlocked, "progress": min(value, target)}
        if unlocked and entry.get("visibility") != "public":
            # 解锁后展示真实条件，不再显示“隐藏成就”占位
            entry["requirement"] = entry.get("condition", entry.get("requirement", ""))
            entry["hidden"] = "none"
        if entry.get("visibility", "public") != "public" and not unlocked and include_hidden:
            # Root 可见完整信息与真实条件
            items.append({**entry, "requirement": entry.get("condition", entry.get("requirement", ""))})
            continue
        # 普通用户：partial 只给线索，full 完全保密
        entry["claimed"] = award_map.get(item["id"]) is not None
        items.append(mask_locked(entry, unlocked))
    equipped = title_payload(user.equipped_title)
    if equipped:
        match = next((x for x in items if x["id"] == equipped["id"]), None)
        if not match or not match["unlocked"]:
            equipped = None
    return {
        "equipped": equipped,
        "stats": stats,
        "titles": items,
        "coins": int(user.coins or 0),
        "points": int(user.points or 0),
        "unclaimed": sum(1 for x in items if x.get("unlocked") and not x.get("claimed") and x.get("exp_reward")),
    }


def is_title_unlocked(db: Session, user: User, title_id: str) -> bool:
    data = titles_for_user(db, user)
    return any(item["id"] == title_id and item["unlocked"] for item in data["titles"])


def _level_of(user: User) -> int:
    return level_progress(user.points).level


def unlocked_title_ids(db: Session, user: User) -> list[str]:
    stats = user_stats(db, user)
    stats["level"] = _level_of(user)
    unlocked = []
    for item in title_catalog():
        if item.get("grant") == "manual":
            continue
        if int(stats.get(item["stat"], 0) or 0) >= int(item["target"] or 1):
            unlocked.append(item["id"])
    return unlocked


def sync_user_titles(db: Session, user: User, *, notify: bool = True, digest: bool = False) -> list[dict]:
    """Grant every newly unlocked title, optionally notifying by in-app message and email."""
    existing = set(
        db.execute(select(TitleAward.title_id).where(TitleAward.user_uid == user.uid)).scalars().all()
    )
    new_titles = []
    for title_id in unlocked_title_ids(db, user):
        if title_id in existing:
            continue
        payload = title_payload(title_id)
        if payload is None:
            continue
        db.add(TitleAward(user_uid=user.uid, title_id=title_id))
        new_titles.append(payload)

    if new_titles and notify:
        if digest:
            names = "、".join(f"{item['icon']} {item['name']}" for item in new_titles)
            notify_user(
                db,
                user,
                NotificationType.ACHIEVEMENT,
                f"获得 {len(new_titles)} 个新称号",
                f"你解锁了：{names}。可在「称号中心」中佩戴，佩戴后会显示在个人主页和评论区。",
                related_entity_type="title",
                send_email=True,
            )
        else:
            for item in new_titles:
                notify_user(
                    db,
                    user,
                    NotificationType.ACHIEVEMENT,
                    f"获得称号「{item['name']}」",
                    f"{item['icon']} {item['name']}：{item.get('description', '')}。可在「称号中心」中佩戴。",
                    related_entity_type="title",
                    send_email=True,
                )
    return new_titles


def sync_after_action(db: Session, user: User | None, *, digest: bool = True) -> None:
    """Best-effort award hook for write endpoints; never breaks the main action."""
    if user is None:
        return
    try:
        new_titles = sync_user_titles(db, user, notify=True, digest=digest)
        if new_titles:
            db.commit()
    except Exception:  # pragma: no cover - awarding must not fail user writes
        db.rollback()


def awarded_titles(db: Session, user: User) -> list[dict]:
    rows = db.exec(
        select(TitleAward.title_id, TitleAward.awarded_at)
        .where(TitleAward.user_uid == user.uid)
        .order_by(TitleAward.awarded_at.asc())
    ).all()
    items = []
    for title_id, awarded_at in rows:
        payload = title_payload(title_id)
        if payload:
            items.append({**payload, "description": next((x["description"] for x in title_catalog() if x["id"] == payload["id"]), ""), "awarded_at": awarded_at})
    return items
