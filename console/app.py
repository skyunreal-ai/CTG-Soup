#!/usr/bin/env python3
"""CTG 管理面板（9999）— 受控 root 级运维台

设计原则：
- 只暴露白名单操作（发布 / 服务 / 文件 / 配置 / 日志 / 数据库），不提供任意 shell
- 全部写操作要求登录会话 + CSRF + 审计日志
- 密码 bcrypt + TOTP 两步验证 + 失败锁定
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import os
import re
import secrets
import shutil
import subprocess
import urllib.request
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import bcrypt
import pyotp
import qrcode
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

BASE = Path("/www/wwwroot/panel9999")
DATA = BASE / "data"
STATIC = BASE / "static"
CERTS = BASE / "certs"
DEPLOY = Path("/www/wwwroot/ctg-deploy")
SRC = Path("/www/wwwroot/ctg")
ENV_FILE = SRC / "backend" / ".env"
NODE_BIN = "/root/.nvm/versions/node/v22.23.3/bin"

STATE_FILE = DATA / "panel.json"
TOTP_FILE = DATA / "totp.json"
SECRET_FILE = DATA / "session.key"
AUDIT_FILE = DATA / "audit.jsonl"
INITIAL_PW_FILE = DATA / "initial-password.txt"

ALLOWED_ROOTS = [
    "/www/wwwroot/ctg",
    "/www/wwwroot/ctg-deploy",
    "/www/server/panel/vhost/nginx",
    "/www/wwwlogs",
]
READ_ONLY_ROOTS = ["/www/wwwlogs"]
FORBIDDEN_PREFIX = [str(DATA), str(CERTS), str(BASE / "venv")]

SERVICES = [
    ("nginx", "Nginx（Web 入口）"),
    ("ctg-red-api", "CTG Red API :10101"),
    ("ctg-green-api", "CTG Green API :10102"),
    ("postgresql", "PostgreSQL"),
    ("redis-server", "Redis"),
    ("mysql", "MySQL"),
]

LOG_SOURCES = {
    "nginx_access": ("/www/wwwlogs/ctg.071572.xyz.log", "公网访问日志"),
    "nginx_error": ("/www/wwwlogs/ctg.071572.xyz.error.log", "Nginx 错误日志"),
    "red": ("journal:ctg-red-api", "Red API 日志"),
    "green": ("journal:ctg-green-api", "Green API 日志"),
    "panel": ("journal:ctg-panel", "面板自身日志"),
}

COOKIE = "ctgpanel"
SESSION_TTL = 8 * 3600
PBKDF_ALPHABET = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

# ---------------------------------------------------------------- 基础设施

_state_lock = threading.Lock()
_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()
_attempts: dict[str, dict] = {}
_attempts_lock = threading.Lock()
_pending_setup: dict[str, dict] = {}


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def b64d(txt: str) -> bytes:
    return base64.urlsafe_b64decode(txt + "=" * (-len(txt) % 4))


def load_json(path: Path, default):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def save_json(path: Path, obj) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def secret_key() -> bytes:
    if not SECRET_FILE.exists():
        SECRET_FILE.write_bytes(secrets.token_bytes(32))
        os.chmod(SECRET_FILE, 0o600)
    return SECRET_FILE.read_bytes()


SECRET = secret_key()


def audit(ip: str, action: str, detail: str = "", ok: bool = True) -> None:
    rec = {"ts": now_str(), "ip": ip, "action": action, "detail": detail[:500], "ok": ok}
    try:
        with open(AUDIT_FILE, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        if AUDIT_FILE.stat().st_size > 5 * 1024 * 1024:
            os.replace(AUDIT_FILE, DATA / f"audit-{int(time.time())}.jsonl")
    except Exception:
        pass


def ensure_init() -> str | None:
    DATA.mkdir(parents=True, exist_ok=True)
    created = None
    with _state_lock:
        state = load_json(STATE_FILE, {})
        if "password_hash" not in state:
            pw = "".join(secrets.choice(PBKDF_ALPHABET) for _ in range(14))
            state = {
                "password_hash": bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode(),
                "created": now_str(),
                "initial": True,
            }
            save_json(STATE_FILE, state)
            INITIAL_PW_FILE.write_text(pw + "\n", encoding="utf-8")
            os.chmod(INITIAL_PW_FILE, 0o600)
            created = pw
    return created


ensure_init()


def check_password(pw: str) -> bool:
    state = load_json(STATE_FILE, {})
    h = state.get("password_hash", "")
    if not h:
        return False
    try:
        return bcrypt.checkpw(pw.encode(), h.encode())
    except Exception:
        return False


def set_password(pw: str) -> None:
    state = load_json(STATE_FILE, {})
    state["password_hash"] = bcrypt.hashpw(pw.encode(), bcrypt.gensalt(rounds=12)).decode()
    state["initial"] = False
    state["password_changed_at"] = now_str()
    save_json(STATE_FILE, state)
    if INITIAL_PW_FILE.exists():
        INITIAL_PW_FILE.unlink()


# ---------------------------------------------------------------- 会话

def new_session() -> tuple[str, str]:
    csrf = secrets.token_urlsafe(18)
    payload = {"sub": "admin", "iat": int(time.time()), "exp": int(time.time()) + SESSION_TTL, "csrf": csrf}
    body = b64e(json.dumps(payload, separators=(",", ":")).encode())
    sig = b64e(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())
    return f"{body}.{sig}", csrf


def parse_session(token: str | None) -> dict | None:
    if not token or "." not in token:
        return None
    try:
        body, sig = token.split(".", 1)
        expect = b64e(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expect):
            return None
        payload = json.loads(b64d(body))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def client_ip(request: Request) -> str:
    host = request.client.host if request.client else ""
    # 经本机 Nginx 反代时取真实客户端 IP（仅信任来自 127.0.0.1 的转发头）
    if host in ("127.0.0.1", "::1"):
        chain = request.headers.get("x-forwarded-for", "")
        if chain:
            first = chain.split(",")[0].strip()
            if first:
                return first
        real = request.headers.get("x-real-ip")
        if real:
            return real
    return host or "unknown"


def require(request: Request, write: bool = False) -> dict:
    token = request.cookies.get(COOKIE) or request.headers.get("x-panel-token")
    payload = parse_session(token)
    if not payload:
        raise HTTPException(status_code=401, detail="未登录或会话已过期")
    if write:
        token = request.headers.get("x-csrf", "")
        if not hmac.compare_digest(token, payload.get("csrf", "")):
            raise HTTPException(status_code=403, detail="CSRF 校验失败，请刷新页面")
    return payload


def set_session_cookie(resp: Response, token: str, request: Request | None = None) -> None:
    proto = ""
    if request is not None:
        proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").split(",")[0].strip().lower()
    secure = proto == "https"
    resp.set_cookie(COOKIE, token, max_age=SESSION_TTL, httponly=True, secure=secure, samesite="lax", path="/")


# ---------------------------------------------------------------- 限流

def rate_check(ip: str) -> None:
    with _attempts_lock:
        rec = _attempts.get(ip)
        if rec and rec.get("lock_until", 0) > time.time():
            left = int(rec["lock_until"] - time.time())
            raise HTTPException(status_code=429, detail=f"失败次数过多，请 {left // 60 + 1} 分钟后再试")


def rate_fail(ip: str) -> None:
    with _attempts_lock:
        rec = _attempts.setdefault(ip, {"fails": 0, "lock_until": 0})
        rec["fails"] += 1
        if rec["fails"] >= 5:
            rec["fails"] = 0
            rec["lock_until"] = time.time() + 900


def rate_ok(ip: str) -> None:
    with _attempts_lock:
        _attempts.pop(ip, None)


# ---------------------------------------------------------------- TOTP

def totp_state() -> dict:
    return load_json(TOTP_FILE, {})


def totp_verify(secret: str, code: str) -> int | None:
    code = code.strip().replace(" ", "")
    if not re.fullmatch(r"\d{6}", code):
        return None
    totp = pyotp.TOTP(secret)
    step = int(time.time()) // 30
    for candidate in (step - 1, step, step + 1):
        if hmac.compare_digest(totp.at(candidate * 30), code):
            return candidate
    return None


def verify_second_factor(code: str) -> tuple[bool, str]:
    st = totp_state()
    if not st.get("secret"):
        return False, "尚未绑定验证器"
    code = code.strip().upper().replace(" ", "")
    step = totp_verify(st["secret"], code)
    if step is not None:
        if step <= int(st.get("last_step", 0)):
            return False, "该验证码已使用，请等待下一个"
        st["last_step"] = step
        save_json(TOTP_FILE, st)
        return True, ""
    # 恢复码
    for idx, h in enumerate(st.get("recovery", [])):
        try:
            if bcrypt.checkpw(code.encode(), h.encode()):
                st["recovery"].pop(idx)
                save_json(TOTP_FILE, st)
                return True, "recovery"
        except Exception:
            continue
    return False, "验证码不正确"


def gen_recovery() -> tuple[list[str], list[str]]:
    plain, hashed = [], []
    for _ in range(10):
        raw = "".join(secrets.choice(PBKDF_ALPHABET) for _ in range(8))
        code = f"{raw[:4]}-{raw[4:]}"
        plain.append(code)
        hashed.append(bcrypt.hashpw(code.encode(), bcrypt.gensalt(rounds=10)).decode())
    return plain, hashed


# ---------------------------------------------------------------- 系统命令

def sh(cmd: str, timeout: int = 6) -> str:
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def service_state(unit: str) -> str:
    return sh(f"systemctl is-active {unit} 2>/dev/null") or "unknown"


def health(port: int) -> bool:
    r = subprocess.run(
        ["curl", "-fsS", "--max-time", "4", f"http://127.0.0.1:{port}/health"],
        capture_output=True, text=True,
    )
    return r.returncode == 0


def slot_version(color: str) -> str:
    try:
        return (DEPLOY / color / "VERSION").read_text(encoding="utf-8").strip()
    except Exception:
        return ""


def active_color() -> str:
    try:
        return (DEPLOY / "nginx" / "active.color").read_text(encoding="utf-8").strip() or "unknown"
    except Exception:
        return "unknown"


# ---------------------------------------------------------------- 任务队列

def job_start(name: str, argv: list[str], timeout: int = 1500) -> str:
    with _jobs_lock:
        for j in _jobs.values():
            if j["status"] == "running":
                raise HTTPException(status_code=409, detail=f"已有任务运行中：{j['name']}")
        jid = uuid.uuid4().hex[:12]
        _jobs[jid] = {"id": jid, "name": name, "status": "running", "started": now_str(),
                      "ended": "", "code": None, "output": []}
    job = _jobs[jid]

    def runner() -> None:
        env = os.environ.copy()
        env["PATH"] = NODE_BIN + ":" + env.get("PATH", "/usr/local/bin:/usr/bin:/bin")
        env["DEBIAN_FRONTEND"] = "noninteractive"
        killed = {"v": False}

        def killer() -> None:
            killed["v"] = True
            try:
                proc.kill()
            except Exception:
                pass

        proc = None
        try:
            proc = subprocess.Popen(argv, cwd=str(DEPLOY), stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT, text=True, bufsize=1, env=env)
            timer = threading.Timer(timeout, killer)
            timer.daemon = True
            timer.start()
            for line in proc.stdout:
                job["output"].append(line.rstrip("\n"))
                if len(job["output"]) > 4000:
                    del job["output"][:1000]
            proc.wait()
            timer.cancel()
            job["code"] = proc.returncode
            if killed["v"]:
                job["status"] = "timeout"
            else:
                job["status"] = "ok" if proc.returncode == 0 else "fail"
        except Exception as exc:
            job["output"].append(f"[panel] 启动失败：{exc}")
            job["status"] = "fail"
        finally:
            job["ended"] = now_str()

    threading.Thread(target=runner, daemon=True).start()
    return jid


# ---------------------------------------------------------------- 路径守卫

def safe_path(raw: str, write: bool = False) -> Path:
    if not raw:
        raise HTTPException(status_code=400, detail="缺少路径")
    p = Path(raw)
    if not p.is_absolute():
        raise HTTPException(status_code=400, detail="必须是绝对路径")
    rp = Path(os.path.realpath(p))
    s = str(rp)
    if not any(s == r or s.startswith(r + "/") for r in ALLOWED_ROOTS):
        raise HTTPException(status_code=403, detail="该路径不在允许范围内")
    if any(s == f or s.startswith(f + "/") for f in FORBIDDEN_PREFIX):
        raise HTTPException(status_code=403, detail="面板自身数据不可读写")
    if write and any(s == r or s.startswith(r + "/") for r in READ_ONLY_ROOTS):
        raise HTTPException(status_code=403, detail="该目录只读")
    return rp


# ---------------------------------------------------------------- 登录接口

@app.post("/api/login")
async def login(request: Request):
    ip = client_ip(request)
    rate_check(ip)
    body = await request.json()
    pw = str(body.get("password", ""))
    if not check_password(pw):
        rate_fail(ip)
        audit(ip, "login", "密码错误", False)
        raise HTTPException(status_code=401, detail="密码错误")
    rate_ok(ip)
    st = totp_state()
    if not st.get("secret"):
        token = secrets.token_urlsafe(24)
        secret = pyotp.random_base32()
        _pending_setup[token] = {"secret": secret, "exp": time.time() + 600, "ip": ip}
        return {"setup": True, "token": token}
    audit(ip, "login", "密码通过，等待动态码")
    return {"need_2fa": True}


@app.post("/api/login/2fa")
async def login_2fa(request: Request):
    ip = client_ip(request)
    rate_check(ip)
    body = await request.json()
    ok, why = verify_second_factor(str(body.get("code", "")))
    if not ok:
        rate_fail(ip)
        audit(ip, "login", f"二次验证失败：{why}", False)
        raise HTTPException(status_code=401, detail=why)
    rate_ok(ip)
    token, csrf = new_session()
    resp = JSONResponse({"ok": True, "csrf": csrf, "token": token})
    set_session_cookie(resp, token, request)
    audit(ip, "login", "登录成功" + ("（恢复码）" if why == "recovery" else ""))
    return resp


@app.get("/api/setup/qr")
def setup_qr(token: str):
    rec = _pending_setup.get(token)
    if not rec or rec["exp"] < time.time():
        raise HTTPException(status_code=400, detail="绑定链接已过期，请重新登录")
    uri = pyotp.TOTP(rec["secret"]).provisioning_uri(name="admin", issuer_name="CTG-Panel")
    img = qrcode.make(uri)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return Response(content=buf.getvalue(), media_type="image/png",
                    headers={"Cache-Control": "no-store"})


@app.get("/api/setup/info")
def setup_info(token: str):
    rec = _pending_setup.get(token)
    if not rec or rec["exp"] < time.time():
        raise HTTPException(status_code=400, detail="绑定链接已过期，请重新登录")
    secret = rec["secret"]
    uri = pyotp.TOTP(secret).provisioning_uri(name="admin", issuer_name="CTG-Panel")
    grouped = " ".join(secret[i:i + 4] for i in range(0, len(secret), 4))
    return JSONResponse({"secret": secret, "grouped": grouped, "uri": uri,
                         "issuer": "CTG-Panel", "account": "admin",
                         "digits": 6, "period": 30, "algorithm": "SHA1",
                         "expires_in": max(0, int(rec["exp"] - time.time()))},
                        headers={"Cache-Control": "no-store"})


@app.post("/api/setup/confirm")
async def setup_confirm(request: Request):
    body = await request.json()
    token = str(body.get("token", ""))
    rec = _pending_setup.get(token)
    if not rec or rec["exp"] < time.time():
        raise HTTPException(status_code=400, detail="绑定链接已过期，请重新登录")
    step = totp_verify(rec["secret"], str(body.get("code", "")))
    if step is None:
        raise HTTPException(status_code=400, detail="验证码不正确，请检查手机时间")
    plain, hashed = gen_recovery()
    save_json(TOTP_FILE, {"secret": rec["secret"], "last_step": step, "recovery": hashed,
                          "bound_at": now_str()})
    _pending_setup.pop(token, None)
    sess, csrf = new_session()
    resp = JSONResponse({"ok": True, "csrf": csrf, "recovery": plain, "token": sess})
    set_session_cookie(resp, sess, request)
    audit(client_ip(request), "totp", "绑定验证器成功")
    return resp


@app.post("/api/logout")
async def logout(request: Request):
    resp = JSONResponse({"ok": True})
    resp.delete_cookie(COOKIE, path="/")
    return resp


@app.get("/api/me")
def me(request: Request):
    payload = require(request)
    st = totp_state()
    return {"ok": True, "csrf": payload["csrf"], "recovery_left": len(st.get("recovery", [])),
            "initial_password": (load_json(STATE_FILE, {}) or {}).get("initial", False)}


# ---------------------------------------------------------------- 概览

@app.get("/api/overview")
def overview(request: Request):
    require(request)
    active = active_color()
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(max_workers=8) as ex:
        fs = {c: ex.submit(service_state, f"ctg-{c}-api") for c in ("red", "green")}
        fh = {c: ex.submit(health, p) for c, p in (("red", 10101), ("green", 10102))}
        fcode = ex.submit(sh, "curl -sk -o /dev/null -w '%{http_code}' --max-time 4 https://ctg.071572.xyz/")
        fver = ex.submit(sh, "curl -sk --max-time 4 https://ctg.071572.xyz/api/version")
        colors = {c: {"service": fs[c].result(), "health": fh[c].result(), "version": slot_version(c)}
                  for c in ("red", "green")}
        pub_code = fcode.result()
        pub_ver_raw = fver.result()
    try:
        pub_ver = json.loads(pub_ver_raw).get("version", "")
    except Exception:
        pub_ver = ""
    mem = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            k, v = line.split(":", 1)
            mem[k] = int(v.strip().split()[0])
    except Exception:
        pass
    disk = shutil.disk_usage("/www")
    try:
        uptime = float(Path("/proc/uptime").read_text().split()[0])
    except Exception:
        uptime = 0
    load = os.getloadavg()
    return {
        "active": active,
        "colors": colors,
        "nginx": service_state("nginx"),
        "public": {"code": pub_code, "version": pub_ver},
        "mem": {"total": mem.get("MemTotal", 0) * 1024, "available": mem.get("MemAvailable", 0) * 1024},
        "disk": {"total": disk.total, "used": disk.used, "free": disk.free},
        "load": load,
        "uptime": uptime,
        "time": now_str(),
        "initial_password": (load_json(STATE_FILE, {}) or {}).get("initial", False),
    }


@app.get("/api/deploy/status")
def deploy_status(request: Request):
    require(request)
    return {
        "active": active_color(),
        "red": {"version": slot_version("red"), "service": service_state("ctg-red-api"), "health": health(10101)},
        "green": {"version": slot_version("green"), "service": service_state("ctg-green-api"), "health": health(10102)},
        "public": sh("curl -sk --max-time 6 https://ctg.071572.xyz/api/version"),
        "nginx_conf": sh("grep -c 'ctg-deploy' /www/server/panel/vhost/nginx/ctg.071572.xyz.conf"),
    }


@app.post("/api/deploy/run")
async def deploy_run(request: Request):
    payload = require(request, write=True)
    body = await request.json()
    target = _deploy_target(body.get("target"))
    jid = job_start(f"部署到 {target}", ["bash", str(DEPLOY / "deploy.sh"), target], timeout=1800)
    audit(client_ip(request), "deploy", f"target={target} job={jid}", True)
    return {"job": jid, "target": target}


@app.post("/api/deploy/action")
async def deploy_action(request: Request):
    require(request, write=True)
    body = await request.json()
    action = body.get("action")
    color = body.get("color")
    table = {
        "preflight": (["bash", str(DEPLOY / "preflight.sh")], "预演自检"),
        "verify": (["bash", str(DEPLOY / "verify.sh")], "公网验收"),
        "promote": (["bash", str(DEPLOY / "promote.sh"), color or ""], f"切换到 {color}"),
        "rollback": (["bash", str(DEPLOY / "rollback.sh")], "回滚"),
        "status": (["bash", str(DEPLOY / "status.sh")], "状态查询"),
    }
    if action not in table:
        raise HTTPException(status_code=400, detail="不支持的动作")
    argv, name = table[action]
    if action == "promote" and color not in ("red", "green", "legacy"):
        raise HTTPException(status_code=400, detail="颜色不合法")
    jid = job_start(name, argv, timeout=300)
    audit(client_ip(request), "deploy", f"{action} {color or ''} job={jid}", True)
    return {"job": jid}


@app.get("/api/job/{jid}")
def job_info(jid: str, request: Request):
    require(request)
    job = _jobs.get(jid)
    if not job:
        raise HTTPException(status_code=404, detail="任务不存在")
    return {"id": job["id"], "name": job["name"], "status": job["status"], "code": job["code"],
            "started": job["started"], "ended": job["ended"], "output": job["output"][-1200:]}


# ---------------------------------------------------------------- 服务

@app.get("/api/services")
def services(request: Request):
    require(request)
    out = []
    for unit, label in SERVICES:
        out.append({"unit": unit, "label": label, "state": service_state(unit),
                    "since": sh(f"systemctl show -p ActiveEnterTimestamp --value {unit}")})
    return {"items": out}


@app.post("/api/service/action")
async def service_action(request: Request):
    require(request, write=True)
    body = await request.json()
    unit = str(body.get("unit", ""))
    action = str(body.get("action", ""))
    if unit not in [u for u, _ in SERVICES]:
        raise HTTPException(status_code=400, detail="不在白名单内的服务")
    if action not in ("start", "stop", "restart", "reload"):
        raise HTTPException(status_code=400, detail="不支持的操作")
    if action == "reload" and unit != "nginx":
        raise HTTPException(status_code=400, detail="仅 Nginx 支持 reload")
    if unit == "nginx" and action == "stop":
        raise HTTPException(status_code=400, detail="禁止停止 Nginx（会导致站点不可用）")
    r = subprocess.run(["systemctl", action, unit], capture_output=True, text=True, timeout=120)
    ok = r.returncode == 0
    audit(client_ip(request), "service", f"{action} {unit}" + ("" if ok else f" 失败:{r.stderr[:200]}"), ok)
    if not ok:
        raise HTTPException(status_code=500, detail=(r.stderr or r.stdout or "操作失败").strip()[:400])
    time.sleep(0.6)
    return {"ok": True, "state": service_state(unit)}


# ---------------------------------------------------------------- 文件

@app.get("/api/files")
def files(request: Request, path: str):
    require(request)
    p = safe_path(path)
    if not p.exists():
        raise HTTPException(status_code=404, detail="路径不存在")
    if p.is_file():
        st = p.stat()
        return {"type": "file", "path": str(p), "size": st.st_size, "mtime": int(st.st_mtime)}
    items = []
    try:
        for entry in sorted(p.iterdir(), key=lambda e: (not e.is_dir(), e.name.lower())):
            if entry.name in (".git", "node_modules", "__pycache__", "venv"):
                continue
            try:
                st = entry.stat()
                items.append({"name": entry.name, "dir": entry.is_dir(), "size": st.st_size,
                              "mtime": int(st.st_mtime), "link": entry.is_symlink()})
            except Exception:
                continue
    except PermissionError:
        raise HTTPException(status_code=403, detail="没有权限读取该目录")
    return {"type": "dir", "path": str(p), "items": items}


@app.get("/api/file")
def file_read(request: Request, path: str):
    require(request)
    p = safe_path(path)
    if not p.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    size = p.stat().st_size
    if size > 3 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="文件超过 3MB，请下载后编辑")
    raw = p.read_bytes()
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(status_code=415, detail="二进制文件，无法在线编辑")
    return {"path": str(p), "content": text, "size": size, "mtime": int(p.stat().st_mtime)}


@app.post("/api/file/save")
async def file_save(request: Request):
    require(request, write=True)
    body = await request.json()
    p = safe_path(str(body.get("path", "")), write=True)
    content = str(body.get("content", ""))
    if not p.exists():
        raise HTTPException(status_code=404, detail="文件不存在")
    st = p.stat()
    if st.st_size > 3 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="文件过大")
    backup = p.with_name(p.name + ".bak-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(p, backup)
    tmp = p.with_name(p.name + ".pantmp")
    tmp.write_text(content, encoding="utf-8")
    os.chmod(tmp, st.st_mode)
    try:
        os.chown(tmp, st.st_uid, st.st_gid)
    except Exception:
        pass
    os.replace(tmp, p)
    audit(client_ip(request), "file", f"保存 {p}（备份 {backup.name}）")
    return {"ok": True, "backup": backup.name}


@app.post("/api/file/delete")
async def file_delete(request: Request):
    require(request, write=True)
    body = await request.json()
    p = safe_path(str(body.get("path", "")), write=True)
    if body.get("confirm") != "DELETE":
        raise HTTPException(status_code=400, detail="需要输入 DELETE 确认")
    if p == Path("/www/wwwroot/ctg") or p == DEPLOY:
        raise HTTPException(status_code=400, detail="禁止删除项目根目录")
    if p.is_dir():
        shutil.rmtree(p)
    else:
        p.unlink()
    audit(client_ip(request), "file", f"删除 {p}")
    return {"ok": True}


@app.post("/api/file/mkdir")
async def file_mkdir(request: Request):
    require(request, write=True)
    body = await request.json()
    parent = safe_path(str(body.get("path", "")), write=True)
    name = str(body.get("name", "")).strip()
    if not name or "/" in name or name in (".", ".."):
        raise HTTPException(status_code=400, detail="目录名不合法")
    target = parent / name
    target.mkdir(parents=False, exist_ok=False)
    audit(client_ip(request), "file", f"新建目录 {target}")
    return {"ok": True}


@app.post("/api/file/upload")
async def file_upload(request: Request, path: str = Form(...), file: UploadFile = File(...)):
    require(request, write=True)
    parent = safe_path(path, write=True)
    name = os.path.basename(file.filename or "upload.bin")
    name = re.sub(r"[^\w.\-()\u4e00-\u9fa5 ]+", "_", name)[:120] or "upload.bin"
    target = parent / name
    size = 0
    with open(target, "wb") as fh:
        while chunk := await file.read(1024 * 1024):
            size += len(chunk)
            if size > 50 * 1024 * 1024:
                fh.close()
                target.unlink(missing_ok=True)
                raise HTTPException(status_code=413, detail="文件超过 50MB")
            fh.write(chunk)
    audit(client_ip(request), "file", f"上传 {target}（{size} 字节）")
    return {"ok": True, "path": str(target), "size": size}


@app.get("/api/file/download")
def file_download(request: Request, path: str):
    require(request)
    p = safe_path(path)
    if not p.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    audit(client_ip(request), "file", f"下载 {p}")
    return FileResponse(str(p), filename=p.name)


# ---------------------------------------------------------------- 配置

@app.get("/api/env")
def env_read(request: Request):
    require(request)
    if not ENV_FILE.exists():
        raise HTTPException(status_code=404, detail=".env 不存在")
    text = ENV_FILE.read_text(encoding="utf-8")
    return {"path": str(ENV_FILE), "content": text}


@app.post("/api/env/save")
async def env_save(request: Request):
    require(request, write=True)
    body = await request.json()
    content = str(body.get("content", ""))
    if not ENV_FILE.exists():
        raise HTTPException(status_code=404, detail=".env 不存在")
    st = ENV_FILE.stat()
    backup = ENV_FILE.with_name(".env.bak-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(ENV_FILE, backup)
    tmp = ENV_FILE.with_name(".env.pantmp")
    tmp.write_text(content, encoding="utf-8")
    os.chmod(tmp, st.st_mode)
    try:
        os.chown(tmp, st.st_uid, st.st_gid)
    except Exception:
        pass
    os.replace(tmp, ENV_FILE)
    audit(client_ip(request), "env", f"保存 .env（备份 {backup.name}）")
    return {"ok": True, "backup": backup.name, "note": "需要重启 red/green 服务才会生效"}


@app.get("/api/nginx/site")
def nginx_site(request: Request):
    require(request)
    path = Path("/www/server/panel/vhost/nginx/ctg.071572.xyz.conf")
    if not path.exists():
        raise HTTPException(status_code=404, detail="站点配置不存在")
    return {"path": str(path), "content": path.read_text(encoding="utf-8")}


# ---------------------------------------------------------------- 日志

@app.get("/api/logs")
def logs(request: Request, source: str = "nginx_error", lines: int = 200):
    require(request)
    if source not in LOG_SOURCES:
        raise HTTPException(status_code=400, detail="未知日志源")
    target, _ = LOG_SOURCES[source]
    lines = max(20, min(int(lines), 800))
    if target.startswith("journal:"):
        unit = target.split(":", 1)[1]
        out = sh(f"journalctl -u {unit} -n {lines} --no-pager -o short-iso 2>/dev/null", timeout=10)
    else:
        out = sh(f"tail -n {lines} {target} 2>/dev/null", timeout=10)
    return {"source": source, "content": out}


@app.get("/api/audit")
def audit_list(request: Request, limit: int = 200):
    require(request)
    limit = max(10, min(limit, 500))
    if not AUDIT_FILE.exists():
        return {"items": []}
    raw = AUDIT_FILE.read_text(encoding="utf-8", errors="ignore").splitlines()[-limit:]
    items = []
    for line in raw:
        try:
            items.append(json.loads(line))
        except Exception:
            continue
    return {"items": list(reversed(items))}


# ---------------------------------------------------------------- 数据库

@app.post("/api/db/query")
async def db_query(request: Request):
    require(request, write=True)
    body = await request.json()
    sql = str(body.get("sql", "")).strip()
    if not sql:
        raise HTTPException(status_code=400, detail="SQL 为空")
    readonly = bool(re.match(r"(?is)^\s*(select|show|explain|with|\\d)\b", sql))
    if not readonly and body.get("confirm") != "RUN":
        raise HTTPException(status_code=400, detail="非查询语句需要在确认框输入 RUN")
    cmd = ["psql", "postgresql://ctg:ctg@127.0.0.1:5432/ctg", "-X", "-A", "-F", " | ", "-c", sql]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        raise HTTPException(status_code=500, detail="服务器未安装 psql 客户端")
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="SQL 执行超时（60 秒）")
    audit(client_ip(request), "db", f"{sql[:200]}（{'只读' if readonly else '写入'}）", r.returncode == 0)
    if r.returncode != 0:
        return JSONResponse(status_code=400, content={"ok": False, "error": (r.stderr or "").strip()[:2000]})
    return {"ok": True, "output": (r.stdout or "").strip()[:200000], "readonly": readonly}


# ---------------------------------------------------------------- 称号

@app.get("/api/titles")
def titles_overview(request: Request):
    """称号目录（含隐藏成就）与发放统计，仅 Root 控制台可见。"""
    require(request)
    code = (
        "import sys,json;"
        "sys.path.insert(0,'/www/wwwroot/ctg/backend');"
        "from app.services.titles import title_catalog;"
        "print(json.dumps(title_catalog(), ensure_ascii=False))"
    )
    try:
        r = subprocess.run(
            ["/www/wwwroot/ctg/backend/venv/bin/python", "-c", code],
            capture_output=True, text=True, timeout=30,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"读取称号目录失败：{exc}")
    if r.returncode != 0:
        raise HTTPException(status_code=500, detail=(r.stderr or "读取称号目录失败")[:500])
    try:
        catalog = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="称号目录解析失败")

    counts: dict[str, int] = {}
    q = subprocess.run(
        ["psql", "postgresql://ctg:ctg@127.0.0.1:5432/ctg", "-X", "-A", "-F", "\t",
         "-c", "select title_id, count(*) from title_awards group by title_id"],
        capture_output=True, text=True, timeout=30,
    )
    if q.returncode == 0:
        for line in (q.stdout or "").splitlines():
            parts = line.split("\t")
            if len(parts) == 2 and parts[1].isdigit():
                counts[parts[0]] = int(parts[1])

    for item in catalog:
        item["awarded_count"] = counts.get(item["id"], 0)
    catalog.sort(key=lambda x: (0 if x.get("kind") == "level" else 1, x.get("target") or 0))
    return {
        "catalog": catalog,
        "counts": counts,
        "total": len(catalog),
        "hidden": sum(1 for x in catalog if x.get("visibility") != "public"),
        "awards": sum(counts.values()),
    }


# ---------------------------------------------------------------- 安全设置

@app.get("/api/security")
def security_info(request: Request):
    require(request)
    st = totp_state()
    state = load_json(STATE_FILE, {})
    return {"totp_bound": bool(st.get("secret")), "bound_at": st.get("bound_at", ""),
            "recovery_left": len(st.get("recovery", [])),
            "password_changed_at": state.get("password_changed_at", ""),
            "initial_password": state.get("initial", False)}


@app.post("/api/security/password")
async def security_password(request: Request):
    require(request, write=True)
    ip = client_ip(request)
    rate_check(ip)
    body = await request.json()
    if not check_password(str(body.get("old", ""))):
        rate_fail(ip)
        audit(ip, "security", "修改密码：原密码错误", False)
        raise HTTPException(status_code=401, detail="原密码错误")
    ok, why = verify_second_factor(str(body.get("code", "")))
    if not ok:
        rate_fail(ip)
        audit(ip, "security", f"修改密码：{why}", False)
        raise HTTPException(status_code=401, detail=why)
    new = str(body.get("new", ""))
    if len(new) < 12:
        raise HTTPException(status_code=400, detail="新密码至少 12 位")
    set_password(new)
    rate_ok(ip)
    audit(ip, "security", "修改密码成功")
    return {"ok": True}


@app.post("/api/security/totp-reset")
async def security_totp_reset(request: Request):
    require(request, write=True)
    ip = client_ip(request)
    body = await request.json()
    if not check_password(str(body.get("password", ""))):
        rate_fail(ip)
        raise HTTPException(status_code=401, detail="密码错误")
    ok, why = verify_second_factor(str(body.get("code", "")))
    if not ok:
        rate_fail(ip)
        raise HTTPException(status_code=401, detail=why)
    if not body.get("confirm"):
        raise HTTPException(status_code=400, detail="需要勾选确认")
    if TOTP_FILE.exists():
        TOTP_FILE.unlink()
    audit(ip, "security", "重置 TOTP（下次登录需重新绑定）")
    return {"ok": True, "note": "已解除绑定，退出后重新登录即可扫码绑定新设备"}


@app.post("/api/security/recovery")
async def security_recovery(request: Request):
    require(request, write=True)
    body = await request.json()
    if not check_password(str(body.get("password", ""))):
        raise HTTPException(status_code=401, detail="密码错误")
    ok, why = verify_second_factor(str(body.get("code", "")))
    if not ok:
        raise HTTPException(status_code=401, detail=why)
    st = totp_state()
    plain, hashed = gen_recovery()
    st["recovery"] = hashed
    save_json(TOTP_FILE, st)
    audit(client_ip(request), "security", "重新生成恢复码")
    return {"ok": True, "recovery": plain}


# ---------------------------------------------------------------- 静态页面

@app.middleware("http")
async def headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    resp.headers["Cache-Control"] = "no-store"
    return resp



# ---------------------------------------------------------------- LTDA 镜像

LTDA_SHARED = DEPLOY / "shared"
LTDA_BACKEND_ENV = Path("/www/wwwroot/ctg/backend/.env")


def _read_json(path: Path, default: dict) -> dict:
    try:
        data = json.loads(path.read_text("utf-8"))
        return data if isinstance(data, dict) else default
    except Exception:
        return default


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), "utf-8")
    tmp.replace(path)


def ltda_settings() -> dict:
    return {"soup_enabled": True, "ranking_enabled": False,
            **_read_json(LTDA_SHARED / "ltda-settings.json", {})}


def ltda_status() -> dict:
    return _read_json(LTDA_SHARED / "ltda-sync.json", {"state": "idle"})


def ltda_token() -> str:
    try:
        for line in LTDA_BACKEND_ENV.read_text("utf-8").splitlines():
            if line.startswith("LTDA_SYNC_TOKEN="):
                return line.split("=", 1)[1].strip()
    except Exception:
        pass
    return ""


def psql_json(sql: str):
    cmd = ["psql", "postgresql://ctg:ctg@127.0.0.1:5432/ctg", "-X", "-t", "-A", "-c", sql]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if r.returncode != 0:
        raise HTTPException(status_code=500, detail=(r.stderr or "查询失败").strip()[:400])
    out = (r.stdout or "").strip() or "[]"
    try:
        return json.loads(out)
    except Exception:
        return []


@app.get("/api/ltda/overview")
def ltda_overview(request: Request):
    require(request)
    counts = psql_json("select coalesce(json_object_agg(section, n), '{}'::json) from "
                       "(select section, count(*)::int as n from ltda_pages group by section) t")
    return {"settings": ltda_settings(), "status": ltda_status(), "counts": counts}


@app.put("/api/ltda/settings")
async def ltda_settings_update(request: Request):
    require(request, write=True)
    body = await request.json()
    allowed = {k: bool(v) for k, v in body.items() if k in ("soup_enabled", "ranking_enabled")}
    if not allowed:
        raise HTTPException(status_code=400, detail="没有可更新的字段")
    data = ltda_settings()
    data.update(allowed)
    data["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    _write_json(LTDA_SHARED / "ltda-settings.json", data)
    audit(client_ip(request), "ltda", f"settings {allowed}", True)
    return {"ok": True, "settings": data}


@app.get("/api/ltda/pages")
def ltda_pages(request: Request, section: str = "competition"):
    require(request)
    if section not in ("soup", "competition"):
        raise HTTPException(status_code=400, detail="section 不合法")
    rows = psql_json(
        "select coalesce(json_agg(row_to_json(t) order by slug), '[]'::json) from ("
        "select slug, title, published, rating_stars, rating_votes, updated_at::text "
        f"from ltda_pages where section = '{section}') t")
    return {"items": rows, "total": len(rows)}


@app.post("/api/ltda/publish")
async def ltda_publish(request: Request):
    require(request, write=True)
    body = await request.json()
    slug = str(body.get("slug", "")).strip()
    if not re.fullmatch(r"[a-z0-9\-]{1,120}", slug):
        raise HTTPException(status_code=400, detail="slug 不合法")
    published = "true" if body.get("published") else "false"
    psql_json(f"update ltda_pages set published = {published}, updated_at = now() where slug = '{slug}' returning id")
    audit(client_ip(request), "ltda", f"publish {slug}={published}", True)
    return {"ok": True, "slug": slug, "published": body.get("published")}


@app.post("/api/ltda/sync")
async def ltda_sync(request: Request):
    require(request, write=True)
    body = await request.json()
    full = bool(body.get("full"))
    token = ltda_token()
    if not token:
        raise HTTPException(status_code=500, detail="未找到 LTDA_SYNC_TOKEN")
    port = 10101 if active_color() == "red" else 10102
    payload = json.dumps({"full": full}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{port}/api/ltda/admin/sync?full={str(full).lower()}",
                                 data=payload, method="POST",
                                 headers={"X-LTDA-Token": token, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            data = json.loads(resp.read().decode() or "{}")
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"触发同步失败：{exc}")
    audit(client_ip(request), "ltda", f"sync full={full}", True)
    return data



# ---------------------------------------------------------------- 控制台更新（GitHub Release）

PANEL_ROOT = Path(__file__).resolve().parent
PANEL_VERSION_FILE = PANEL_ROOT / "VERSION"
GITHUB_REPO = "skyunreal-ai/CTG-Soup"


def panel_version() -> str:
    try:
        return PANEL_VERSION_FILE.read_text(encoding="utf-8").strip() or "0.0.0"
    except OSError:
        return "0.0.0"


def _parse_version(value: str) -> tuple[int, ...]:
    parts = re.findall(r"\d+", value or "")
    return tuple(int(x) for x in parts[:3]) or (0,)


def github_latest_release() -> dict:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest",
        headers={"User-Agent": "ctg-panel", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode() or "{}")


@app.get("/api/update/check")
def update_check(request: Request):
    require(request)
    current = panel_version()
    try:
        release = github_latest_release()
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"无法访问 GitHub：{exc}")
    latest = (release.get("tag_name") or "").lstrip("v")
    return {
        "current": current,
        "latest": latest,
        "has_update": _parse_version(latest) > _parse_version(current),
        "name": release.get("name") or latest,
        "notes": release.get("body") or "",
        "url": release.get("html_url") or f"https://github.com/{GITHUB_REPO}/releases",
        "published_at": release.get("published_at") or "",
    }


@app.post("/api/update/apply")
async def update_apply(request: Request):
    require(request, write=True)
    body = await request.json()
    tag = str(body.get("tag") or "").strip()
    if not re.fullmatch(r"[0-9A-Za-z._-]{1,32}", tag):
        raise HTTPException(status_code=400, detail="版本号不合法")
    script = PANEL_ROOT / "scripts" / "update_console.py"
    if not script.exists():
        raise HTTPException(status_code=500, detail="缺少更新脚本 scripts/update_console.py")
    jid = job_start(f"控制台更新 {tag}", [str(PANEL_ROOT / "venv/bin/python"), str(script), tag], timeout=900)
    audit(client_ip(request), "console-update", f"tag={tag} job={jid}", True)
    return {"job": jid, "tag": tag}


@app.get("/api/health")
def health_endpoint():
    return {"ok": True, "app": "ctg-panel"}


app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/", response_class=HTMLResponse)
async def index():
    return HTMLResponse((STATIC / "index.html").read_text(encoding="utf-8"))