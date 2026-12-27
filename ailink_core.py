# -*- coding: utf-8 -*-
"""AI 串联开关 — core: config, smart relay, health probes and WinINET proxy switch."""
from __future__ import annotations

import base64
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path

APP_NAME = "AI 串联开关"
APP_ID = "AILinkSwitch"
APP_VERSION = "2.3.3"
SERVICE_TAG = "AILinkSwitch-relay"
# Bump when routing defaults change. Older configs are migrated once, in order;
# defaults added by a migration are only appended when absent, so a user can
# deliberately remove one afterwards without it reappearing on every reload.
CONFIG_SCHEMA = 3
# schema 1 -> 2: Google Antigravity was split out as its own public domain.
# Schema v2 added Antigravity; v3 adds Meta Muse identity domains. Migrations
# only touch canonical configs that already carry an explicit AI list.
AI_DOMAIN_MIGRATIONS = {2: ("antigravity.google",), 3: ("muse.ai", "meta.com", "meta.ai")}
ROUTE_MODES = ("smart", "identity")
# Pure high-bandwidth media delivery endpoints.  In identity-protection mode
# these are the ONLY non-domestic, non-identity destinations explicitly sent
# through the everyday gateway; every other public hostname uses the premium
# AI exit by default.  Keeping this list short and auditable is intentional:
# an omission costs bandwidth, not an identity leak.
DEFAULT_IDENTITY_BYPASS_DOMAINS = ["googlevideo.com", "ytimg.com", "ggpht.com"]

FROZEN = bool(getattr(sys, "frozen", False))
_INTERNET_SETTINGS = r"Software\Microsoft\Windows\CurrentVersion\Internet Settings"

# ---------------------------------------------------------------------------
# v1.3 built-in routing tables (fully overridable from config.json["routing"])
#   ai_domains          : selected AI services -> chosen AI exit
#   direct_domains      : local services -> direct from this host
#   everything else     : default exit (local proxy gateway, or direct)
# AI exit modes: upstream (any authenticated HTTP proxy) | gateway | direct
# Matching is on the hostname itself or any dotted sub-domain.
# ---------------------------------------------------------------------------
DEFAULT_DIRECT_DOMAINS = [
    # Common local-service domains (fully overridable)
    "cn", "qq.com", "weixin.qq.com", "wechat.com", "tencent.com", "gtimg.com", "qlogo.cn",
    "baidu.com", "baidustatic.com", "bdstatic.com", "bcebos.com",
    "bilibili.com", "biliapi.com", "biliapi.net", "hdslb.com", "b23.tv", "acg.tv",
    "taobao.com", "tmall.com", "alicdn.com", "alipay.com", "alipayobjects.com",
    "alibaba.com", "aliyun.com", "aliyuncs.com", "alibabacloud.com", "1688.com",
    "jd.com", "360buyimg.com", "jdcloud.com", "163.com", "126.com", "126.net", "127.net",
    "netease.com", "sina.com.cn", "sina.cn", "weibo.com", "weibocdn.com",
    "zhihu.com", "zhimg.com", "douyin.com", "douyinpic.com", "douyinvod.com", "douyincdn.com",
    "bytedance.com", "byteimg.com", "bytecdn.cn", "toutiao.com", "feishu.cn", "feishu.net",
    "larkoffice.com", "dingtalk.com", "meituan.com", "meituan.net", "dianping.com",
    "xiaohongshu.com", "xhscdn.com", "ctrip.com", "12306.cn", "mi.com", "xiaomi.com",
    "miui.com", "huawei.com", "hicloud.com", "oppo.com", "vivo.com", "lenovo.com", "csdn.net",
    "gitee.com", "oschina.net", "cnblogs.com", "douban.com", "doubanio.com", "kugou.com",
    "kuwo.cn", "yuque.com", "36kr.com", "hupu.com", "tieba.baidu.com", "pinduoduo.com",
    "yangkeduo.com", "ele.me", "amap.com", "autonavi.com", "wps.cn", "kdocs.cn", "smzdm.com",
    "zhihu.com.cn", "zhenfund.com", "qcloud.com", "tencentcloudapi.com", "myqcloud.com",
    "deepseek.com", "deepseek.cn",
]

DEFAULT_AI_DOMAINS = [
    # Google / Gemini
    "google.com", "googleapis.com", "gstatic.com", "googleusercontent.com",
    "google.com.hk", "google.co.jp", "google.co.uk", "google.de", "google.fr", "google.ca",
    "googlevideo.com", "gvt1.com", "gvt2.com", "google-analytics.com",
    "gemini.com", "deepmind.com", "deepmind.google", "ai.google.dev", "aistudio.google.com",
    "makersuite.google.com", "bard.google.com", "notebooklm.google.com", "labs.google.com",
    "notebook.google.com", "jules.google.com", "gemini.google.com", "antigravity.google",
    # Meta Muse / Meta AI. Shared social-login domains belong to the opt-in
    # mobile identity profile, not to the everyday desktop default list.
    "muse.ai", "meta.com", "meta.ai",
    # OpenAI / ChatGPT
    "openai.com", "chatgpt.com", "oaiusercontent.com", "oaistatic.com", "chat.com",
    "auth0.com", "openai.org", "sora.com", "ai.com",
    # Anthropic / Claude
    "anthropic.com", "claude.ai", "claude.com", "claudeusercontent.com",
    # Other AI services
    "perplexity.ai", "pplx.ai", "pplx-res.cloudinary.com", "x.ai", "grok.com",
    "mistral.ai", "huggingface.co", "hf.co", "openrouter.ai", "poe.com", "pi.ai",
    "character.ai", "midjourney.com", "runwayml.com", "copilot.microsoft.com",
    "copilot.github.com", "githubcopilot.com", "api.githubcopilot.com", "cursor.com",
    "cursor.sh", "windsurf.com", "codeium.com", "replit.com",
    "grok.x.ai", "lmarena.ai", "civitai.com", "stability.ai", "elevenlabs.io",
]

DEFAULT_GATEWAY_TEST_URLS = [
    "http://www.gstatic.com/generate_204",
    "http://cp.cloudflare.com/generate_204",
    "http://connectivitycheck.gstatic.com/generate_204",
]

DEFAULT_DETECTION = {
    "enabled": True,
    "cache_seconds": 45,
    "timeout_seconds": 12,
    "required_services": ["gemini", "openai"],
    # Report IP traits factually. Do not reject by default: many premium exits
    # (ISP proxies, dedicated hosting, mobile) carry hosting/proxy markers yet
    # work well with AI services. Users can opt into strict blocking.
    "block_flagged_exit": False,
    "block_on_unknown_ai": False,
    "refresh_on_enable": True,
}

DEFAULT_UPDATE = {
    "enabled": True,
    "feed_url": "",
    "project_url": "https://github.com/progressiveSnorlax/ai-link-switch-public",
    "auto_check": False,
}


def bundle_dir() -> Path:
    """Directory containing bundled resources (PyInstaller _MEIPASS when frozen)."""
    if FROZEN and hasattr(sys, "_MEIPASS"):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent


def data_dir() -> Path:
    """Writable directory beside the executable (or beside sources in dev)."""
    override = os.environ.get("AILINK_DATA_DIR")
    if override:
        return Path(override)
    if FROZEN:
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def config_path() -> Path:
    return data_dir() / "config.json"


def log_dir() -> Path:
    d = data_dir() / "logs"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return d


def load_config() -> dict:
    path = config_path()
    with open(path, "r", encoding="utf-8-sig") as f:
        return normalize_config(json.load(f))


def save_config(cfg: dict) -> None:
    path = config_path()
    tmp = path.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(normalize_config(cfg), f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _clean_domains(items) -> list:
    out = []
    seen = set()
    for raw in items or []:
        d = str(raw).strip().lower().strip(".")
        if d.startswith("*."):
            d = d[2:]
        if d.startswith("."):
            d = d[1:]
        if not d or d in seen:
            continue
        seen.add(d)
        out.append(d)
    return out


def normalize_config(cfg: dict) -> dict:
    """Return a clean, canonical v1.3 config with backward-compatible migration.

    Four building blocks, all optional/provider-neutral:
      gateway  — any local HTTP/SOCKS mixed port (0 disables it);
      upstream — any authenticated HTTP proxy used as the optional premium AI exit;
      routing  — which domains go to the AI exit / direct / default exit;
      detection — factual exit IP traits and AI availability checks.
    """
    if not isinstance(cfg, dict):
        cfg = {}
    gw = cfg.get("gateway") if isinstance(cfg.get("gateway"), dict) else {}
    try:
        raw_gw_port = gw.get("mixed_port", 65532)
        gw_port = int(65532 if raw_gw_port is None or raw_gw_port == "" else raw_gw_port)
    except (TypeError, ValueError):
        gw_port = 65532
    gw_port = max(0, min(65535, gw_port))
    cfg["gateway"] = {
        "mixed_host": str(gw.get("mixed_host") or "127.0.0.1"),
        "mixed_port": gw_port,
        "test_urls": list(gw.get("test_urls") or DEFAULT_GATEWAY_TEST_URLS),
    }
    r = cfg.setdefault("relay", {})
    r.setdefault("listen_host", "127.0.0.1")
    try:
        lp = int(r.get("listen_port", 0) or 0)
    except (TypeError, ValueError):
        lp = 0
    r["listen_port"] = lp if 1 <= lp <= 65535 else 0  # 0 = choose a free port on this machine
    r.setdefault("upstream_host", "")
    r.setdefault("upstream_port", 0)
    r.setdefault("upstream_auth", "")
    old_rules = _clean_domains(r.get("rules") if isinstance(r.get("rules"), list) else cfg.get("rules"))
    routing = cfg.get("routing") if isinstance(cfg.get("routing"), dict) else {}
    direct = routing.get("direct_domains")
    if not isinstance(direct, list):
        direct = list(DEFAULT_DIRECT_DOMAINS)
    explicit_ai = isinstance(routing.get("ai_domains"), list) and bool(routing.get("ai_domains"))
    ai = routing.get("ai_domains") or routing.get("residential_domains")
    if not isinstance(ai, list) or not ai:
        ai = list(DEFAULT_AI_DOMAINS) + old_rules
        explicit_ai = False
    else:
        ai = _clean_domains(ai)
    # Migrate only canonical configs that explicitly saved an ai_domains list.
    # Legacy residential_domains/custom rules are custom input and stay untouched.
    try:
        schema = int(cfg.get("schema_version", 1))
    except (TypeError, ValueError):
        schema = 1
    if schema < CONFIG_SCHEMA and explicit_ai:
        for version in range(max(schema, 1) + 1, CONFIG_SCHEMA + 1):
            for domain in AI_DOMAIN_MIGRATIONS.get(version, ()):
                if domain not in ai:
                    ai.append(domain)
    ai_exit = str(routing.get("ai_exit") or "").strip().lower()
    if ai_exit not in ("upstream", "gateway", "direct"):
        ai_exit = "upstream" if str(r.get("upstream_host") or "").strip() else ("gateway" if gw_port > 0 else "direct")
    default_exit = str(routing.get("default_exit") or "").strip().lower()
    if default_exit not in ("gateway", "direct"):
        default_exit = "gateway" if gw_port > 0 else "direct"
    if default_exit == "gateway" and gw_port <= 0:
        default_exit = "direct"
    if ai_exit == "gateway" and gw_port <= 0:
        ai_exit = "direct"
    if ai_exit == "upstream" and not str(r.get("upstream_host") or "").strip():
        ai_exit = "gateway" if gw_port > 0 else "direct"
    route_mode = str(routing.get("mode") or "smart").strip().lower()
    if route_mode not in ROUTE_MODES:
        route_mode = "smart"
    # Identity protection only makes sense with a separate premium exit.
    if route_mode == "identity" and ai_exit != "upstream":
        route_mode = "smart"
    bypass = routing.get("bypass_domains")
    if not isinstance(bypass, list):
        bypass = list(DEFAULT_IDENTITY_BYPASS_DOMAINS)
    cfg["routing"] = {
        "direct_domains": _clean_domains(direct),
        "ai_domains": _clean_domains(ai),
        "bypass_domains": _clean_domains(bypass),
        "ai_exit": ai_exit,
        "default_exit": default_exit,
        "mode": route_mode,
    }
    cfg["schema_version"] = CONFIG_SCHEMA
    # relay.rules mirrors the AI list so older build scripts still read consistently
    r["rules"] = list(cfg["routing"]["ai_domains"])
    det = dict(DEFAULT_DETECTION)
    if isinstance(cfg.get("detection"), dict):
        det.update(cfg["detection"])
    det["enabled"] = bool(det.get("enabled", True))
    try:
        det["cache_seconds"] = max(10, int(det.get("cache_seconds", 90)))
    except (TypeError, ValueError):
        det["cache_seconds"] = 90
    try:
        det["timeout_seconds"] = max(3.0, float(det.get("timeout_seconds", 12)))
    except (TypeError, ValueError):
        det["timeout_seconds"] = 12.0
    req = det.get("required_services")
    det["required_services"] = [str(x).lower() for x in req] if isinstance(req, list) and req else ["gemini", "openai"]
    cfg["detection"] = det
    upd = dict(DEFAULT_UPDATE)
    if isinstance(cfg.get("update"), dict):
        upd.update(cfg["update"])
    cfg["update"] = upd
    ui = cfg.get("ui") if isinstance(cfg.get("ui"), dict) else {}
    close_action = str(ui.get("close_action") or "tray").strip().lower()
    if close_action not in ("tray", "disconnect_exit"):
        close_action = "tray"
    cfg["ui"] = {"close_action": close_action}
    cfg.setdefault("proxy", {"override": "localhost;127.0.0.1;<local>"})
    cfg.setdefault("expected_exit_ip", "")
    cfg.setdefault("probes", {
        "exit_ip_urls": ["https://www.cloudflare.com/cdn-cgi/trace"],
        "ai_check_url": "https://www.google.com/generate_204",
    })
    # Return the canonical schema only; unknown/experimental fields are dropped.
    allowed = ("relay", "expected_exit_ip", "gateway", "routing", "schema_version", "detection", "update", "ui", "probes", "proxy")
    return {k: cfg[k] for k in allowed if k in cfg}


def _append_log(path: Path, msg: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8", errors="replace") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Runtime events (lightweight, thread-safe, in-memory, per process session)
# ---------------------------------------------------------------------------
_EVENT_MAX = 200
_EVENT_TITLE_MAX = 160
_EVENT_DETAIL_MAX = 400
_EVENT_LEVELS = ("info", "ok", "warn", "error")
_EVENTS_LOCK = threading.Lock()
_EVENTS = deque(maxlen=_EVENT_MAX)
_EVENT_SEQ = 0
_EVENT_SESSION = time.strftime("%Y%m%d-%H%M%S") + "-" + os.urandom(2).hex()

# Defensive redaction: callers must never pass secrets, but if a message text
# (e.g. an exception string) happens to carry credentials, scrub them here.
_EVENT_SCRUB = (
    (re.compile(r"(?i)\b(Proxy-Authorization|Authorization|X-Api-Key|Api-Key|api[_-]?key|upstream_auth|access_token|token)\b\s*[:=]\s*(?:Basic|Bearer)?\s*[^\s,;]+"), r"\1=***"),
    (re.compile(r"(?i)\b(Basic|Bearer)\s+[A-Za-z0-9+/=._\-]{4,}"), r"\1 ***"),
    (re.compile(r"://[^/\s@]+@"), "://***@"),
)


def _scrub_event_text(value, limit: int) -> str:
    s = "" if value is None else str(value)
    for pattern, repl in _EVENT_SCRUB:
        s = pattern.sub(repl, s)
    s = s.replace("\r", " ").replace("\n", " ").strip()
    if len(s) > limit:
        s = s[:max(0, limit - 3)] + "..."
    return s


def record_event(kind: str, title: str, detail: str = "", level: str = "info") -> dict:
    """Record one runtime event in the in-memory buffer and return it.

    The buffer is process-local (one "session" per process), keeps at most
    _EVENT_MAX newest events and is never written to disk. Do not pass secrets
    in any field; common credential shapes are redacted defensively.
    """
    global _EVENT_SEQ
    lv = str(level or "info").strip().lower()
    if lv not in _EVENT_LEVELS:
        lv = "info"
    now = time.time()
    ev_kind = _scrub_event_text(kind, 48) or "event"
    ev_title = _scrub_event_text(title, _EVENT_TITLE_MAX)
    ev_detail = _scrub_event_text(detail, _EVENT_DETAIL_MAX)
    with _EVENTS_LOCK:
        _EVENT_SEQ += 1
        ev = {
            "id": _EVENT_SEQ,
            "session": _EVENT_SESSION,
            "ts": now,
            "time": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now)),
            "kind": ev_kind,
            "title": ev_title,
            "detail": ev_detail,
            "level": lv,
        }
        _EVENTS.append(ev)
    return dict(ev)


def get_events(limit: int = 50) -> list:
    """Return up to `limit` newest events, newest first (copies of the dicts)."""
    try:
        n = int(limit)
    except (TypeError, ValueError):
        n = 50
    if n <= 0:
        return []
    with _EVENTS_LOCK:
        items = list(_EVENTS)[-n:]
    items.reverse()
    return [dict(e) for e in items]


# Consecutive identical detection summaries are recorded once so the periodic
# background probe does not flood the event buffer.
_LAST_DETECT_EVENT = {"sig": None}


def clear_events() -> int:
    """Drop all buffered events; returns how many were removed."""
    with _EVENTS_LOCK:
        n = len(_EVENTS)
        _EVENTS.clear()
        _LAST_DETECT_EVENT["sig"] = None
    return n


def _record_detect_event(cfg: dict, rep: dict) -> None:
    """Record a fresh exit-detection summary (never keys/auth/URL credentials)."""
    try:
        code, badge, detail = evaluate_exit_state(cfg, rep)
    except Exception:
        return
    sig = "%s|%s|%s" % (code, badge, detail)
    with _EVENTS_LOCK:
        if _LAST_DETECT_EVENT.get("sig") == sig:
            return
        _LAST_DETECT_EVENT["sig"] = sig
    if code == "ok":
        record_event("detect", "出口检测通过：" + str(badge), str(detail), "ok")
    else:
        record_event("detect", "出口检测未通过：" + str(badge), str(detail),
                     "warn" if badge == "有标记" else "error")


# ---------------------------------------------------------------------------
# Smart relay (HTTP proxy protocol, CONNECT tunnel for HTTPS)
# ---------------------------------------------------------------------------
class RelayServer:
    def __init__(self, cfg: dict):
        r = cfg["relay"]
        self.listen = (str(r["listen_host"]), int(r["listen_port"]))
        up_host, up_port = str(r.get("upstream_host") or ""), int(r.get("upstream_port") or 0)
        self.up = (up_host, up_port) if up_host and up_port else None
        auth_plain = str(r.get("upstream_auth") or "")
        self.auth = ("Basic " + base64.b64encode(auth_plain.encode("utf-8")).decode("ascii")) if auth_plain else ""
        g = cfg["gateway"]
        self.gateway = (str(g["mixed_host"]), int(g["mixed_port"]))
        if self.gateway[1] <= 0:
            self.gateway = None
        routing = cfg["routing"]
        self.rules = tuple(routing["ai_domains"])
        self.direct_rules = tuple(routing["direct_domains"])
        self.bypass_rules = tuple(routing.get("bypass_domains", DEFAULT_IDENTITY_BYPASS_DOMAINS))
        self.route_mode = str(routing.get("mode", "smart")).lower()
        if self.route_mode not in ROUTE_MODES:
            self.route_mode = "smart"
        self.ai_exit = str(routing.get("ai_exit", "upstream")).lower()
        self.default_exit = str(routing.get("default_exit", "gateway")).lower()
        if self.ai_exit not in ("upstream", "gateway", "direct"):
            self.ai_exit = "direct"
        if self.ai_exit == "upstream" and not self.up:
            self.ai_exit = "gateway" if self.gateway else "direct"
        if self.ai_exit == "gateway" and not self.gateway:
            self.ai_exit = "direct"
        if self.route_mode == "identity" and self.ai_exit != "upstream":
            self.route_mode = "smart"
        if self.default_exit not in ("gateway", "direct"):
            self.default_exit = "direct"
        if self.default_exit == "gateway" and not self.gateway:
            self.default_exit = "direct"
        self.expected_exit_ip = str(cfg.get("expected_exit_ip", ""))
        self.started_at = time.time()
        self._log_path = log_dir() / "relay.log"
        self._log_lock = threading.Lock()
        self._srv = None
        self._stats_lock = threading.Lock()
        self._stats = {
            "conn_total": 0,
            "conn_active": 0,
            "up_bytes": 0,
            "down_bytes": 0,
            "last_activity": 0.0,
            "by_route": {k: {"conns": 0, "up_bytes": 0, "down_bytes": 0}
                         for k in ("upstream", "gateway", "direct")},
            "by_class": {k: {"conns": 0, "up_bytes": 0, "down_bytes": 0}
                         for k in ("ai", "direct", "default")},
        }
        self._rotate_if_needed()

    def _rotate_if_needed(self) -> None:
        try:
            if self._log_path.exists() and self._log_path.stat().st_size > 2_000_000:
                old = self._log_path.with_suffix(".old.log")
                if old.exists():
                    old.unlink()
                self._log_path.rename(old)
        except OSError:
            pass

    def log(self, msg: str) -> None:
        with self._log_lock:
            _append_log(self._log_path, msg)

    @staticmethod
    def _matches(host: str, rules) -> bool:
        for r in rules:
            if host == r or host.endswith("." + r):
                return True
        return False

    def classify_for(self, host: str) -> str:
        """Return the rule class for a target hostname: ai | direct | default."""
        h = (host or "").lower().strip(".")
        if self._is_local_literal(h):
            return "direct"
        if self._matches(h, self.rules):
            return "ai"
        if self._matches(h, self.direct_rules):
            return "direct"
        return "default"

    @staticmethod
    def _is_local_literal(host: str) -> bool:
        """True for loopback/private/link-local literals and reserved LAN names.

        Proxy clients sometimes forward literal private addresses even though
        browsers bypass them via ProxyOverride.  Such targets must never be
        sent to a paid upstream or the local gateway.
        """
        h = (host or "").strip("[]").lower().rstrip(".")
        if h == "localhost" or h.endswith((".localhost", ".local", ".home.arpa")):
            return True
        try:
            ip = ipaddress.ip_address(h)
        except ValueError:
            return False
        return not ip.is_global or ip.is_multicast

    def _classify(self, host: str):
        h = (host or "").lower().strip(".")
        cls = self.classify_for(h)
        # Audited bulk-media delivery is an explicit bypass in BOTH modes.
        # Previously only identity mode checked it, so daily smart mode sent
        # googlevideo.com (also present in the AI list) through the capped
        # premium exit.  Direct wins, then bypass, then the selected mode.
        is_bypass = bool(self.gateway) and cls != "direct" and self._matches(h, self.bypass_rules)
        if is_bypass:
            cls = "default"
        if self.route_mode == "identity":
            # Fail-safe policy: direct/CN stays direct, audited bulk media may
            # use the local gateway, EVERYTHING ELSE defaults to the premium
            # exit. New services therefore work before they are ever listed.
            if self.classify_for(h) == "direct":
                route = "direct"
            elif is_bypass:
                route = "gateway"
            else:
                route = self.ai_exit
        elif self.classify_for(h) == "direct":
            route = "direct"
        elif is_bypass:
            route = "gateway"
        elif cls == "ai":
            route = self.ai_exit
        else:
            route = self.default_exit
        if route not in self._stats["by_route"]:
            route = "direct"
        return route, cls

    def route_for(self, host: str) -> str:
        """Return upstream | gateway | direct for a target hostname."""
        return self._classify(host)[0]

    def via_proxy(self, host: str) -> bool:
        return self.route_for(host) == "upstream"

    # ---- live statistics (in-memory only, never persisted, thread-safe) ----
    def _stats_conn_open(self, route: str, cls: str) -> None:
        now = time.time()
        with self._stats_lock:
            s = self._stats
            s["conn_total"] += 1
            s["conn_active"] += 1
            s["last_activity"] = now
            for bucket in (s["by_route"].get(route), s["by_class"].get(cls)):
                if bucket is not None:
                    bucket["conns"] += 1

    def _stats_conn_close(self, route: str, cls: str) -> None:
        now = time.time()
        with self._stats_lock:
            s = self._stats
            if s["conn_active"] > 0:
                s["conn_active"] -= 1
            s["last_activity"] = now

    def _stats_add(self, route: str, cls: str, up: int = 0, down: int = 0) -> None:
        up = int(up or 0)
        down = int(down or 0)
        if up <= 0 and down <= 0:
            return
        now = time.time()
        with self._stats_lock:
            s = self._stats
            s["up_bytes"] += up
            s["down_bytes"] += down
            s["last_activity"] = now
            for bucket in (s["by_route"].get(route), s["by_class"].get(cls)):
                if bucket is not None:
                    bucket["up_bytes"] += up
                    bucket["down_bytes"] += down

    def stats_snapshot(self) -> dict:
        """Return a JSON-safe copy of the live counters (no hosts or secrets)."""
        with self._stats_lock:
            s = self._stats
            snap = {
                "uptime": max(0, int(time.time() - self.started_at)),
                "up_bytes": int(s["up_bytes"]),
                "down_bytes": int(s["down_bytes"]),
                "conn_total": int(s["conn_total"]),
                "conn_active": int(s["conn_active"]),
                "by_route": {k: {"conns": int(v["conns"]), "up_bytes": int(v["up_bytes"]),
                                 "down_bytes": int(v["down_bytes"])}
                             for k, v in s["by_route"].items()},
                "by_class": {k: {"conns": int(v["conns"]), "up_bytes": int(v["up_bytes"]),
                                 "down_bytes": int(v["down_bytes"])}
                             for k, v in s["by_class"].items()},
                "last_activity": int(s["last_activity"]) if s["last_activity"] else 0,
            }
        return snap

    def _connect_via_gateway(self, host: str, port: int) -> socket.socket:
        """Open a CONNECT tunnel through the local everyday proxy channel."""
        remote = socket.create_connection(self.gateway, timeout=20)
        remote.settimeout(45)
        req = ("CONNECT %s:%d HTTP/1.1\r\nHost: %s:%d\r\nProxy-Connection: keep-alive\r\n\r\n"
               % (host, port, host, port))
        remote.sendall(req.encode("ascii", "replace"))
        resp = b""
        while b"\r\n\r\n" not in resp and len(resp) < 65536:
            d = remote.recv(4096)
            if not d:
                break
            resp += d
        first = resp.split(b"\r\n", 1)[0]
        if b" 200" not in first:
            try:
                remote.close()
            except OSError:
                pass
            raise OSError("gateway refused: %r" % first[:80])
        return remote

    @staticmethod
    def _pipe(a: socket.socket, b: socket.socket, on_bytes=None) -> None:
        """Copy a -> b until EOF/error and close both; on_bytes(n) reports
        every chunk that was actually forwarded (best effort, never raises)."""
        try:
            while True:
                d = a.recv(65536)
                if not d:
                    break
                b.sendall(d)
                if on_bytes is not None:
                    try:
                        on_bytes(len(d))
                    except Exception:
                        pass
        except OSError:
            pass
        finally:
            for s in (a, b):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    s.close()
                except OSError:
                    pass

    @staticmethod
    def _parse_authority(target: str):
        if target.startswith("["):
            host, _, rest = target[1:].partition("]")
            port = int(rest.lstrip(":") or 443)
            return host, port
        host, _, port = target.rpartition(":")
        if not host:
            return target, 443
        return host, int(port)

    def _status_response(self) -> bytes:
        body = json.dumps({
            "service": SERVICE_TAG,
            "version": APP_VERSION,
            "pid": os.getpid(),
            "listen": f"{self.listen[0]}:{self.listen[1]}",
            "upstream": f"{self.up[0]}:{self.up[1]}" if self.up else "",
            "gateway": f"{self.gateway[0]}:{self.gateway[1]}" if self.gateway else "",
            "expected_exit_ip": self.expected_exit_ip,
            "rules": list(self.rules),
            "route_mode": self.route_mode,
            "route_counts": {
                "ai": len(self.rules),
                "direct": len(self.direct_rules),
                "bypass": len(self.bypass_rules),
                "default": "ai_exit (identity)" if self.route_mode == "identity" else "default_exit",
            },
            "ai_exit": self.ai_exit,
            "default_exit": self.default_exit,
            "uptime": int(time.time() - self.started_at),
            "stats": self.stats_snapshot(),
        }, ensure_ascii=False).encode("utf-8")
        head = ("HTTP/1.1 200 OK\r\nContent-Type: application/json; charset=utf-8\r\n"
                "Content-Length: %d\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n" % len(body)).encode("ascii")
        return head + body

    def handle(self, client: socket.socket) -> None:
        """Serve one client socket; active-connection count is always released."""
        ctx = {"keys": None}
        try:
            self._handle_conn(client, ctx)
        finally:
            keys = ctx.get("keys")
            if keys is not None:
                self._stats_conn_close(keys[0], keys[1])

    def _handle_conn(self, client: socket.socket, ctx: dict) -> None:
        client.settimeout(30)
        try:
            buf = b""
            while b"\r\n\r\n" not in buf and len(buf) < 65536:
                d = client.recv(4096)
                if not d:
                    client.close()
                    return
                buf += d
            if b"\r\n\r\n" not in buf:
                client.close()
                return
            head, rest = buf.split(b"\r\n\r\n", 1)
            lines = head.split(b"\r\n")
            parts = lines[0].split(b" ")
            if len(parts) < 2:
                client.close()
                return
            method = parts[0].upper().decode("ascii", "replace")
            target = parts[1].decode("utf-8", "replace")

            # Local status endpoint (direct request to the relay, not proxied).
            if method == "GET" and target.split("?", 1)[0] == "/__ailink/status":
                client.sendall(self._status_response())
                client.close()
                return

            if method == "CONNECT":
                host, port = self._parse_authority(target)
                route, cls = self._classify(host)
                ctx["keys"] = (route, cls)
                self._stats_conn_open(route, cls)
                try:
                    if route == "upstream":
                        if not self.up:
                            raise OSError("upstream not configured")
                        remote = socket.create_connection(self.up, timeout=25)
                        remote.settimeout(75)
                        req = ("CONNECT %s:%d HTTP/1.1\r\nHost: %s:%d\r\n"
                               "Proxy-Authorization: %s\r\n\r\n") % (host, port, host, port, self.auth)
                        remote.sendall(req.encode("ascii", "replace"))
                        resp = b""
                        while b"\r\n\r\n" not in resp:
                            d = remote.recv(4096)
                            if not d:
                                raise OSError("upstream closed")
                            resp += d
                        first = resp.split(b"\r\n", 1)[0]
                        if b" 200" not in first:
                            raise OSError("upstream refused: %r" % first[:80])
                        extra = resp.split(b"\r\n\r\n", 1)[1]
                        client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                        if extra:
                            client.sendall(extra)
                    elif route == "gateway" and self.gateway:
                        remote = self._connect_via_gateway(host, port)
                        client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                    else:
                        remote = socket.create_connection((host, port), timeout=25)
                        remote.settimeout(75)
                        client.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
                    if rest:
                        remote.sendall(rest)
                        self._stats_add(route, cls, up=len(rest))
                    t = threading.Thread(
                        target=self._pipe, args=(client, remote),
                        kwargs={"on_bytes": lambda n, r=route, k=cls: self._stats_add(r, k, up=n)},
                        daemon=True)
                    t.start()
                    self._pipe(remote, client,
                               on_bytes=lambda n, r=route, k=cls: self._stats_add(r, k, down=n))
                    return
                except (OSError, ValueError) as exc:
                    self.log("CONNECT %s:%d via=%s failed: %s" % (host, port, route, exc))
                    try:
                        client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
                    except OSError:
                        pass
                    try:
                        client.close()
                    except OSError:
                        pass
                    return

            # Plain HTTP proxying (absolute-form request target).
            from urllib.parse import urlsplit
            u = urlsplit(target)
            host = u.hostname or ""
            port = u.port or 80
            if not host:
                client.sendall(b"HTTP/1.1 400 Bad Request\r\nContent-Length: 0\r\n\r\n")
                client.close()
                return
            route, cls = self._classify(host)
            ctx["keys"] = (route, cls)
            self._stats_conn_open(route, cls)
            try:
                if route in ("upstream", "gateway") and (self.up if route == "upstream" else self.gateway):
                    remote = socket.create_connection(self.up if route == "upstream" else self.gateway, timeout=25)
                    remote.settimeout(75)
                    # Strip any client-supplied proxy auth; add ours only for upstream.
                    kept = [ln for ln in lines[1:] if not ln.lower().startswith(b"proxy-authorization:")]
                    hdrs = [b"Proxy-Authorization: " + self.auth.encode("ascii")] if route == "upstream" else []
                    payload = lines[0] + b"\r\n" + b"\r\n".join(hdrs + kept) + b"\r\n\r\n" + rest
                else:
                    remote = socket.create_connection((host, port), timeout=25)
                    remote.settimeout(75)
                    kept = [ln for ln in lines[1:] if not ln.lower().startswith((b"proxy-authorization:", b"proxy-connection:"))]
                    path = (u.path or "/") + ("?" + u.query if u.query else "")
                    try:
                        version = parts[2] if len(parts) > 2 else b"HTTP/1.1"
                    except Exception:
                        version = b"HTTP/1.1"
                    request_line = method.encode("ascii", "replace") + b" " + path.encode("ascii", "replace") + b" " + version
                    payload = request_line + b"\r\n" + b"\r\n".join(kept) + b"\r\n\r\n" + rest
                remote.sendall(payload)
                self._stats_add(route, cls, up=len(payload))
                t = threading.Thread(
                    target=self._pipe, args=(client, remote),
                    kwargs={"on_bytes": lambda n, r=route, k=cls: self._stats_add(r, k, up=n)},
                    daemon=True)
                t.start()
                self._pipe(remote, client,
                           on_bytes=lambda n, r=route, k=cls: self._stats_add(r, k, down=n))
            except (OSError, ValueError) as exc:
                self.log("HTTP %s via=%s failed: %s" % (host, route, exc))
                try:
                    client.sendall(b"HTTP/1.1 502 Bad Gateway\r\nContent-Length: 0\r\n\r\n")
                except OSError:
                    pass
                try:
                    client.close()
                except OSError:
                    pass
        except OSError:
            try:
                client.close()
            except OSError:
                pass

    def serve_forever(self) -> None:
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            try:
                srv.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            except OSError:
                pass
        srv.bind(self.listen)
        srv.listen(256)
        self._srv = srv
        self.log("relay %s started pid=%d ai_exit=%s default_exit=%s upstream=%s gateway=%s route_counts=ai:%d,direct:%d" % (
            self.listen, os.getpid(), self.ai_exit, self.default_exit, self.up, self.gateway,
            len(self.rules), len(self.direct_rules)))
        record_event("relay_start", "本地分流服务已启动",
                     "监听 %s:%d · AI 出口 %s · 默认出口 %s · 规则 ai:%d/direct:%d" % (
                         self.listen[0], self.listen[1], self.ai_exit, self.default_exit,
                         len(self.rules), len(self.direct_rules)), "ok")
        try:
            while True:
                client, _ = srv.accept()
                threading.Thread(target=self.handle, args=(client,), daemon=True).start()
        except OSError as exc:
            self.log("relay accept loop ended: %s" % exc)
        finally:
            try:
                srv.close()
            except OSError:
                pass
            record_event("relay_stop", "本地分流服务已停止",
                         "监听 %s:%d" % (self.listen[0], self.listen[1]), "info")


def run_relay(cfg: dict) -> int:
    try:
        RelayServer(cfg).serve_forever()
        return 0
    except OSError as exc:
        _append_log(log_dir() / "relay.log", "relay could not start: %s" % exc)
        record_event("relay_error", "本地分流服务启动失败", str(exc), "error")
        return 1


# ---------------------------------------------------------------------------
# Windows system proxy (WinINET)
# ---------------------------------------------------------------------------
def _wininet_changed() -> None:
    try:
        import ctypes
        wininet = ctypes.windll.wininet
        wininet.InternetSetOptionW(0, 39, 0, 0)  # INTERNET_OPTION_SETTINGS_CHANGED
        wininet.InternetSetOptionW(0, 37, 0, 0)  # INTERNET_OPTION_REFRESH
        try:
            wininet.InternetSetOptionW(0, 42, 0, 0)  # INTERNET_OPTION_REFRESH (older alias)
        except Exception:
            pass
    except Exception:
        pass


def proxy_label(cfg: dict) -> str:
    r = cfg["relay"]
    return "%s:%s" % (r["listen_host"], r["listen_port"])


def _server_matches_relay(server: str, cfg: dict) -> bool:
    if not server:
        return False
    want = proxy_label(cfg).lower()
    found = False
    for raw in server.split(";"):
        p = raw.strip().lower()
        if not p:
            continue
        if "=" in p:
            scheme, val = (part.strip() for part in p.split("=", 1))
            # Only HTTP/HTTPS proxy assignments route to our HTTP relay.
            # A SOCKS-only assignment pointing at the same port is someone else.
            if scheme not in ("http", "https") or val != want:
                return False
            found = True
        else:
            if p != want:
                return False
            found = True
    return found


def read_proxy_state(cfg: dict) -> dict:
    import winreg
    enable = 0
    server = ""
    override = ""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _INTERNET_SETTINGS, 0, winreg.KEY_READ) as k:
            try:
                enable = int(winreg.QueryValueEx(k, "ProxyEnable")[0])
            except FileNotFoundError:
                enable = 0
            try:
                server = str(winreg.QueryValueEx(k, "ProxyServer")[0])
            except FileNotFoundError:
                server = ""
            try:
                override = str(winreg.QueryValueEx(k, "ProxyOverride")[0])
            except FileNotFoundError:
                override = ""
    except OSError:
        pass
    ours = bool(enable) and _server_matches_relay(server, cfg)
    return {"enable": enable, "server": server, "override": override, "ours": ours}


def set_proxy_enabled(cfg: dict, enabled: bool) -> bool:
    """Turn WinINET proxy on (pointing to our relay) or off. Returns True on success."""
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _INTERNET_SETTINGS, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                pcfg = cfg.get("proxy", {})
                winreg.SetValueEx(k, "ProxyServer", 0, winreg.REG_SZ, proxy_label(cfg))
                winreg.SetValueEx(k, "ProxyOverride", 0, winreg.REG_SZ,
                                  str(pcfg.get("override", "localhost;127.0.0.1;<local>")))
                winreg.SetValueEx(k, "ProxyEnable", 0, winreg.REG_DWORD, 1)
            else:
                winreg.SetValueEx(k, "ProxyEnable", 0, winreg.REG_DWORD, 0)
        _wininet_changed()
    except OSError:
        record_event("proxy_error", "系统代理开启失败" if enabled else "系统代理关闭失败",
                     "无法写入系统代理设置（注册表访问被拒绝）", "error")
        return False
    try:
        label = proxy_label(cfg)
    except Exception:
        label = ""
    if enabled:
        record_event("proxy_on", "系统代理已开启", "代理服务器：%s" % label, "info")
        routing = cfg.get("routing") or {}
        record_event("split_on", "分流已开启",
                     "AI 出口：%s · 默认出口：%s" % (routing.get("ai_exit") or "未配置",
                                                 routing.get("default_exit") or "未配置"),
                     "ok")
    else:
        record_event("proxy_off", "系统代理已关闭", "代理服务器：%s" % label, "info")
        record_event("split_off", "分流已关闭", "", "info")
    return True


# ---------------------------------------------------------------------------
# Relay process management
# ---------------------------------------------------------------------------
def port_open(host: str, port: int, timeout: float = 0.45) -> bool:
    if int(port) <= 0:
        return False
    try:
        s = socket.create_connection((host, int(port)), timeout=timeout)
        s.close()
        return True
    except OSError:
        return False


def relay_status(cfg: dict, timeout: float = 1.2):
    """Returns (status_json_or_None, port_open_bool)."""
    r = cfg["relay"]
    host, port = str(r["listen_host"]), int(r["listen_port"])
    if port <= 0:
        return None, False
    if not port_open(host, port, 0.5):
        return None, False
    try:
        import httpx
        with httpx.Client(trust_env=False, timeout=timeout) as c:
            resp = c.get("http://%s:%d/__ailink/status" % (host, port))
            if resp.status_code == 200:
                j = resp.json()
                if j.get("service") == SERVICE_TAG:
                    return j, True
    except Exception:
        pass
    return None, True


def relay_stats(cfg: dict, timeout: float = 1.2) -> dict:
    """Live relay statistics from /__ailink/status ({} when unavailable).

    Convenience wrapper around relay_status(); the returned dict is the
    "stats" object of the status JSON (keys: uptime, up_bytes, down_bytes,
    conn_total, conn_active, by_route, by_class, last_activity).
    """
    info, open_ = relay_status(cfg, timeout=timeout)
    stats = info.get("stats") if isinstance(info, dict) else None
    if not open_ or not isinstance(stats, dict):
        return {}
    return dict(stats)


def _pick_free_port(host: str) -> int:
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind((host, 0))
            return int(s.getsockname()[1])
        finally:
            s.close()
    except OSError:
        return 0


def ensure_relay(cfg: dict, wait_seconds: float = 12.0) -> bool:
    r = cfg["relay"]
    host, port = str(r["listen_host"]), int(r.get("listen_port") or 0)
    if port > 0 and port_open(host, port):
        return True
    if port <= 0:
        # 自动模式：为本机挑选一个可用的回环端口，并把实际端口写入本机配置。
        for _ in range(8):
            cand = _pick_free_port(host)
            if cand and not port_open(host, cand, 0.12):
                port = cand
                break
        if port <= 0:
            _append_log(log_dir() / "app.log", "auto port selection failed")
            record_event("relay_error", "本地分流服务启动失败", "无法自动选择可用端口", "error")
            return False
        r["listen_port"] = port
        try:
            save_config(cfg)
        except OSError as exc:
            _append_log(log_dir() / "app.log", "auto port selected=%d but could not persist: %s" % (port, exc))
    try:
        if FROZEN:
            args = [sys.executable, "--relay", "--port", str(port)]
        else:
            args = [sys.executable, str(Path(__file__).resolve().parent / "ai_link_switch.py"), "--relay", "--port", str(port)]
        flags = 0x08000000 | 0x00000200  # CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen(
            args,
            cwd=str(data_dir()),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=flags,
            close_fds=True,
        )
    except OSError as exc:
        _append_log(log_dir() / "app.log", "spawn relay failed: %s" % exc)
        record_event("relay_error", "本地分流服务启动失败", "无法启动后台进程：%s" % type(exc).__name__, "error")
        return False
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        if port_open(host, port, 0.3):
            record_event("relay_start", "本地分流服务已启动",
                         "监听 %s:%d" % (host, port), "ok")
            return True
        time.sleep(0.15)
    record_event("relay_error", "本地分流服务启动超时",
                 "监听 %s:%d 未就绪，请查看 logs/relay.log" % (host, port), "error")
    return False


def stop_relay(cfg: dict, wait_seconds: float = 4.0) -> bool:
    """Stop ONLY our own relay process (identified via its /__ailink/status tag).

    Used when the user switches the split off, so the service exists only while
    it is actually needed. A foreign process on the same port is never touched.
    """
    import signal
    info, open_ = relay_status(cfg)
    if not open_:
        return True
    if info is None:
        _append_log(log_dir() / "app.log", "stop relay skipped: port is owned by another service")
        record_event("relay_stop", "未停止本地分流服务",
                     "端口 %s:%s 被其他程序占用，未做处理" % (cfg["relay"]["listen_host"], cfg["relay"]["listen_port"]), "warn")
        return False
    try:
        pid = int(info.get("pid", 0))
    except (TypeError, ValueError):
        pid = 0
    if pid <= 0 or pid == os.getpid():
        record_event("relay_stop", "未停止本地分流服务", "状态中的进程号无效", "warn")
        return False
    host, port = str(cfg["relay"]["listen_host"]), int(cfg["relay"]["listen_port"])
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError as exc:
        _append_log(log_dir() / "app.log", "stop relay failed: %r" % (exc,))
        record_event("relay_stop", "停止本地分流服务失败", "无法结束进程 pid=%d" % pid, "error")
        return False
    deadline = time.time() + wait_seconds
    while time.time() < deadline:
        if not port_open(host, port, 0.25):
            record_event("relay_stop", "本地分流服务已停止", "监听 %s:%d" % (host, port), "info")
            return True
        time.sleep(0.12)
    record_event("relay_stop", "停止本地分流服务超时", "监听 %s:%d 仍被占用" % (host, port), "warn")
    return False


# ---------------------------------------------------------------------------
# Health probes
# ---------------------------------------------------------------------------
def _proxy_escape(s: str) -> str:
    from urllib.parse import quote
    return quote(str(s), safe="")


# ===========================================================================
# Provider-neutral exit detection, IP traits, AI availability probes and
# three-way routing verification.
# ===========================================================================
_DUMMY_GEMINI_KEY = "AIzaSyDUMMY-INVALID-KEY-FOR-CHECK"
_DUMMY_OPENAI_KEY = "sk-invalid-availability-check"
_DUMMY_ANTHROPIC_KEY = "sk-ant-invalid-availability-check"

_AI_SERVICES = {
    "gemini": {"name": "Gemini", "url": "https://generativelanguage.googleapis.com/v1beta/models?key=" + _DUMMY_GEMINI_KEY, "headers": {}},
    "openai": {"name": "ChatGPT", "url": "https://api.openai.com/v1/models",
               "headers": {"Authorization": "Bearer " + _DUMMY_OPENAI_KEY}},
    "anthropic": {"name": "Claude", "url": "https://api.anthropic.com/v1/models",
                  "headers": {"x-api-key": _DUMMY_ANTHROPIC_KEY, "anthropic-version": "2023-06-01"}},
}

# Public builds intentionally avoid shipping a localized country-name table:
# only the neutral ISO-style code returned by the endpoint is displayed.


def _gateway_proxy_url(cfg: dict) -> str:
    g = cfg["gateway"]
    return "http://%s:%s" % (g["mixed_host"], g["mixed_port"])


def _residential_proxy_url(cfg: dict) -> str:
    r = cfg["relay"]
    user, _, pwd = str(r["upstream_auth"]).partition(":")
    return "http://%s:%s@%s:%s" % (
        _proxy_escape(user), _proxy_escape(pwd), r["upstream_host"], r["upstream_port"])


def _ai_exit_url(cfg: dict):
    """Proxy URL for the selected AI exit; None means direct from this host."""
    mode = str((cfg.get("routing") or {}).get("ai_exit", "upstream")).lower()
    if mode == "upstream" and str(cfg["relay"].get("upstream_host") or "").strip():
        return _residential_proxy_url(cfg)
    if mode == "gateway" and int(cfg["gateway"].get("mixed_port") or 0) > 0:
        return _gateway_proxy_url(cfg)
    return None


def probe_gateway(cfg: dict):
    """Probe the local everyday gateway channel (the user's own proxy client).

    Returns (code, title, subtitle); code: ok | down | fail.
    The implementation is deliberately independent from GUI branding / provider.
    """
    import warnings
    warnings.filterwarnings("ignore")
    import httpx
    g = cfg["gateway"]
    host, port = str(g["mixed_host"]), int(g["mixed_port"])
    if port <= 0:
        return ("idle", "未使用", "未配置本地代理通道 · 直连模式")
    if not port_open(host, port, 1.0):
        return ("down", "未连接", "未检测到本地代理通道，请先连接")
    last_err = ""
    for url in g.get("test_urls", DEFAULT_GATEWAY_TEST_URLS):
        try:
            timeout = httpx.Timeout(4.0, connect=2.0)
            with httpx.Client(proxy=_gateway_proxy_url(cfg), timeout=timeout, trust_env=False, verify=False) as c:
                r = c.get(url)
                if r.status_code in (200, 204):
                    return ("ok", "已连接", "通道畅通 · 任意节点均可")
                last_err = "HTTP %s" % r.status_code
        except Exception as exc:
            last_err = type(exc).__name__
    return ("fail", "未连接", "本地代理通道已打开，但当前节点不可用")


def gateway_ready(cfg: dict):
    code, title, subtitle = probe_gateway(cfg)
    if code in ("ok", "idle"):
        return True, ""
    if code == "down":
        return False, "前置本地代理通道未就绪：未检测到本地代理通道已打开并连接。\n请先连接本地代理工具并确认混合端口可用，再开启分流。"
    return False, "本地代理通道未就绪：本地代理通道在线，但当前节点不可用。\n请先重连或切换节点，再开启分流。"



def _parse_trace(text: str) -> dict:
    d = {}
    for line in str(text or "").splitlines():
        if "=" in line:
            k, _, v = line.partition("=")
            d[k.strip()] = v.strip()
    return d


def _cloudflare_trace(proxy_url: str, timeout: float = 10.0) -> dict:
    import httpx
    try:
        t = httpx.Timeout(float(timeout), connect=min(5.0, float(timeout)), read=float(timeout))
        with httpx.Client(proxy=proxy_url, timeout=t, trust_env=False, verify=False) as c:
            r = c.get("https://www.cloudflare.com/cdn-cgi/trace", headers={"Cache-Control": "no-cache"})
            if r.status_code != 200:
                return {"ok": False, "error": "HTTP %s" % r.status_code}
            d = _parse_trace(r.text)
            if not d.get("ip"):
                return {"ok": False, "error": "empty trace"}
            return {"ok": True, "ip": d.get("ip", ""), "loc": d.get("loc", ""), "colo": d.get("colo", ""),
                    "warp": d.get("warp", ""), "http": d.get("http", "")}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__}


def _ip_api_lookup(ip: str, proxy_url: str, timeout: float = 8.0) -> dict:
    """IP type / risk features from ip-api.com (free, no key required)."""
    import httpx
    fields = "status,message,country,countryCode,regionName,city,isp,org,as,proxy,hosting,mobile,query"
    url = "http://ip-api.com/json/%s?fields=%s" % (ip, fields)
    try:
        t = httpx.Timeout(float(timeout), connect=min(4.0, float(timeout)), read=float(timeout))
        with httpx.Client(proxy=proxy_url, timeout=t, trust_env=False, verify=False) as c:
            r = c.get(url, headers={"User-Agent": "AILinkSwitch/1.2"})
            if r.status_code != 200:
                return {"ok": False, "error": "HTTP %s" % r.status_code}
            j = r.json()
            if str(j.get("status", "")).lower() != "success":
                return {"ok": False, "error": str(j.get("message") or "query failed")}
            return {"ok": True, "country": j.get("country", ""), "country_code": j.get("countryCode", ""),
                    "region": j.get("regionName", ""), "city": j.get("city", ""), "isp": j.get("isp", ""),
                    "org": j.get("org", ""), "as": j.get("as", ""), "proxy": bool(j.get("proxy", False)),
                    "hosting": bool(j.get("hosting", False)), "mobile": bool(j.get("mobile", False)),
                    "query": j.get("query", ip)}
    except Exception as exc:
        return {"ok": False, "error": type(exc).__name__}


def _classify_ai(service: str, status: int, text: str) -> str:
    """supported | blocked | unknown — uses only responses to an invalid dummy key."""
    low = str(text or "").lower()
    if service == "gemini":
        if any(k in low for k in ("location is not supported", "failed_precondition", "unsupported_country", "not available in your country", "not available in your region")):
            return "blocked"
        if "api_key_invalid" in low or "api key not valid" in low or "api key expired" in low or status == 200:
            return "supported"
        return "unknown"
    if service == "openai":
        if any(k in low for k in ("unsupported_country", "country, region, or territory not supported", "not available in your country", "not supported in your region", "unsupported region")):
            return "blocked"
        if status == 401 or "invalid_api_key" in low or "incorrect api key" in low:
            return "supported"
        return "unknown"
    if service == "anthropic":
        if any(k in low for k in ("not available in your country", "not available in your region", "not supported in your country", "unsupported_country", "unsupported region")):
            return "blocked"
        if status == 401 or "authentication_error" in low or "invalid x-api-key" in low:
            return "supported"
        return "unknown"
    return "unknown"


def _probe_ai_service(proxy_url: str, service: str, timeout: float = 9.0) -> dict:
    import httpx
    meta = _AI_SERVICES[service]
    t0 = time.time()
    try:
        t = httpx.Timeout(float(timeout), connect=min(5.0, float(timeout)), read=float(timeout))
        with httpx.Client(proxy=proxy_url, timeout=t, trust_env=False, verify=False) as c:
            r = c.get(meta["url"], headers=meta["headers"])
            text = r.text[:8000]
            state = _classify_ai(service, r.status_code, text)
            return {"state": state, "http": r.status_code, "ms": int((time.time() - t0) * 1000),
                    "name": meta["name"]}
    except Exception as exc:
        return {"state": "unknown", "http": 0, "ms": int((time.time() - t0) * 1000),
                "name": meta["name"], "error": type(exc).__name__}


def probe_ai_services(proxy_url: str, timeout: float = 9.0) -> dict:
    from concurrent.futures import ThreadPoolExecutor
    out = {}
    with ThreadPoolExecutor(max_workers=len(_AI_SERVICES)) as ex:
        futs = {name: ex.submit(_probe_ai_service, proxy_url, name, timeout) for name in _AI_SERVICES}
        for name, fut in futs.items():
            try:
                out[name] = fut.result(timeout=float(timeout) + 4)
            except Exception as exc:
                out[name] = {"state": "unknown", "http": 0, "ms": 0, "name": _AI_SERVICES[name]["name"], "error": type(exc).__name__}
    return out


def _classify_exit(geo: dict) -> tuple:
    """Return (quality_code, quality_label, flags)."""
    if not geo or not geo.get("ok"):
        return "unknown", "基础风险未知", []
    flags = []
    if geo.get("proxy"):
        flags.append("代理标记")
    if geo.get("hosting"):
        flags.append("机房/托管")
    if flags:
        return "flagged", "、".join(flags), flags
    if geo.get("mobile"):
        return "mobile", "移动网络", []
    return "residential", "住宅/宽带 ISP", []


_DETECT_CACHE = {"ts": 0.0, "key": "", "report": None}
_ROUTE_VERIFY_CACHE = {"ts": 0.0, "key": "", "ok": False, "msg": ""}
_DETECT_LOCK = threading.Lock()


def detect_exit(cfg: dict, force: bool = False) -> dict:
    """Detect the selected AI exit: AI availability and IP traits.

    All AI requests intentionally use obviously invalid placeholder keys so no
    quota is consumed and no user secret is ever sent by the detector.
    """
    r = cfg["relay"]
    detection = cfg.get("detection") or DEFAULT_DETECTION
    cache_s = int(detection.get("cache_seconds", 90))
    ai_exit = str((cfg.get("routing") or {}).get("ai_exit", "upstream"))
    res_url = _ai_exit_url(cfg)
    gw_url = _gateway_proxy_url(cfg) if int(cfg["gateway"].get("mixed_port") or 0) > 0 else None
    key = "%s|%s|%s|%s" % (ai_exit, str(res_url), cfg.get("expected_exit_ip", ""), bool(detection.get("enabled", True)))
    now = time.time()
    with _DETECT_LOCK:
        cached = _DETECT_CACHE.get("report")
        if not force and cached and _DETECT_CACHE.get("key") == key and now - float(_DETECT_CACHE.get("ts", 0)) < cache_s:
            return cached
    tmo = float(detection.get("timeout_seconds", 12))
    rep = {"ts": now, "ok": False, "ip": "", "country_code": "", "country_name": "", "colo": "", "warp": "",
           "isp": "", "org": "", "asn": "", "city": "", "region": "",
           "hosting": None, "proxy": None, "mobile": None,
           "quality": "unknown", "quality_label": "类型未知", "risk_flags": [], "ai_exit": ai_exit,
           "ai": {}, "required": list(detection.get("required_services", ["gemini", "openai"])),
           "ai_enabled": bool(detection.get("enabled", True)), "gateway": {}, "errors": []}
    trace = _cloudflare_trace(res_url, tmo)
    if not trace.get("ok"):
        rep["errors"].append("ai_exit_trace:" + str(trace.get("error")))
        rep["error"] = "ai_exit_unreachable"
        rep["ts"] = time.time()
        with _DETECT_LOCK:
            _DETECT_CACHE.update(ts=rep["ts"], key=key, report=rep)
        _record_detect_event(cfg, rep)
        return rep
    rep.update(ip=trace["ip"], country_code=str(trace.get("loc", "")).upper(), colo=trace.get("colo", ""), warp=trace.get("warp", ""))
    rep["country_name"] = ""
    rep["ok"] = True
    # Gateway trace is informative only (the relay itself validates gateway health)
    gw_trace = _cloudflare_trace(gw_url, min(tmo, 8.0)) if gw_url else {"ok": False}
    if gw_trace.get("ok"):
        rep["gateway"] = {"ip": gw_trace.get("ip", ""), "loc": gw_trace.get("loc", ""), "colo": gw_trace.get("colo", "")}
    # IP type / risk features: lookup via gateway first; fall back to residential path
    geo = _ip_api_lookup(rep["ip"], gw_url, min(tmo, 8.0)) if gw_url else {"ok": False}
    if not geo.get("ok"):
        geo = _ip_api_lookup(rep["ip"], res_url, min(tmo, 8.0))
    if geo.get("ok"):
        rep.update(isp=geo.get("isp", ""), org=geo.get("org", ""), asn=geo.get("as", ""), city=geo.get("city", ""),
                   region=geo.get("region", ""), hosting=geo.get("hosting"), proxy=geo.get("proxy"), mobile=geo.get("mobile"))
        if geo.get("country_code"):
            rep["country_code"] = str(geo.get("country_code")).upper()
            rep["country_name"] = ""
        q, label, flags = _classify_exit(geo)
        rep.update(quality=q, quality_label=label, risk_flags=flags)
    else:
        rep["errors"].append("ip_quality:" + str(geo.get("error")))
    if rep["ai_enabled"]:
        rep["ai"] = probe_ai_services(res_url, tmo)
    rep["ts"] = time.time()
    with _DETECT_LOCK:
        _DETECT_CACHE.update(ts=rep["ts"], key=key, report=rep)
    _record_detect_event(cfg, rep)
    return rep


def _blocked_required(rep: dict) -> list:
    req = rep.get("required") or []
    out = []
    for name in req:
        st = (rep.get("ai") or {}).get(name, {}).get("state", "unknown")
        if st == "blocked":
            out.append(name)
    return out


def _unknown_required(rep: dict) -> list:
    req = rep.get("required") or []
    out = []
    for name in req:
        st = (rep.get("ai") or {}).get(name, {}).get("state", "unknown")
        if st != "supported":
            out.append(name)
    return out


def _friendly_names(names) -> str:
    return "、".join(_AI_SERVICES.get(n, {}).get("name", n) for n in names)


def full_precheck(cfg: dict):
    """Fresh, fail-closed checks run before the switch is allowed to turn ON.

    Returns (ok, user_message). Never starts a relay or touches system proxy.
    """
    routing = cfg.get("routing") or {}
    uses_gateway = routing.get("default_exit") == "gateway" or routing.get("ai_exit") == "gateway"
    if uses_gateway:
        ok, msg = gateway_ready(cfg)
        if not ok:
            return False, msg
    det = cfg.get("detection") or DEFAULT_DETECTION
    rep = detect_exit(cfg, force=bool(det.get("refresh_on_enable", True)))
    if not rep.get("ok"):
        return False, "优选出口连接失败，无法完成可用性检测。\n请检查上游线路或网络，或切换出口后重试。"
    expected = str(cfg.get("expected_exit_ip", "")).strip()
    if expected and rep.get("ip") != expected:
        return False, "优选出口 IP 异常：%s（应为 %s）。\n已拒绝开启，避免流量从非指定出口发出。" % (rep.get("ip"), expected)
    if not rep.get("ai_enabled"):
        return True, ""
    blocked = _blocked_required(rep)
    if blocked:
        return False, "优选出口（%s）的 AI 可用性检测未通过：%s 当前不可用。\n请切换上游节点/出口后重试；已拒绝开启。" % (
            rep.get("country_code") or "--", _friendly_names(blocked))
    unknown = _unknown_required(rep)
    if unknown and det.get("block_on_unknown_ai", False):
        return False, "优选出口（%s）AI 可用性无法确认：%s。\n检测接口无预期响应，稳妥起见已拒绝开启。" % (
            rep.get("country_code") or "--", _friendly_names(unknown))
    if det.get("block_flagged_exit", False) and rep.get("quality") == "flagged":
        return False, "当前出口带有标记：%s。\n该 IP 可能影响部分 AI 服务；已按严格策略拒绝开启，可在配置中调整。" % "、".join(rep.get("risk_flags") or [])
    return True, ""


def _short_route_detail(rep: dict) -> str:
    cname = rep.get("country_name") or rep.get("country_code") or "未知"
    code = rep.get("country_code") or "--"
    q = {"residential": "住宅宽带", "mobile": "移动网络", "flagged": "机房/代理", "unknown": "类型未知"}.get(rep.get("quality"), "类型未知")
    ai = rep.get("ai") or {}
    if rep.get("ai_enabled") and ai:
        total = len(ai)
        good = sum(1 for v in ai.values() if isinstance(v, dict) and v.get("state") == "supported")
        tail = "AI %d/%d 可用" % (good, total)
    else:
        tail = "AI 检测未开启"
    ip = rep.get("ip") or "--"
    region = code if cname == code else "%s %s" % (cname, code)
    return "%s · %s · %s · %s" % (region, ip, q, tail)


def evaluate_exit_state(cfg: dict, rep: dict):
    """Turn a detection report into (code, badge, detail) for the AI exit card.

    Used both while the switch is OFF (availability preview / auto-detection) and
    while it is ON (before verifying the actual local relay routes).
    """
    det = cfg.get("detection") or DEFAULT_DETECTION
    if not rep.get("ok"):
        return ("bad", "未连通", "优选出口连接失败，请检查上游线路或网络")
    expected = str(cfg.get("expected_exit_ip", "")).strip()
    if expected and rep.get("ip") != expected:
        return ("bad", "不可用", "出口 IP 异常：%s（应为 %s）" % (rep.get("ip"), expected))
    if rep.get("ai_enabled"):
        blocked = _blocked_required(rep)
        if blocked:
            return ("bad", "不可用", "%s 服务不可用：%s" % (
                rep.get("country_code") or "--", _friendly_names(blocked)))
        if det.get("block_on_unknown_ai", False):
            unknown = _unknown_required(rep)
            if unknown:
                return ("bad", "不可用", "AI 可用性待确认：%s 无预期响应" % _friendly_names(unknown))
    if det.get("block_flagged_exit", False) and rep.get("quality") == "flagged":
        return ("bad", "有标记", "IP 特征：%s（如影响使用可更换出口）" % "、".join(rep.get("risk_flags") or []))
    return ("ok", "可用", _short_route_detail(rep))


def verify_relay_routes(cfg: dict, report: dict, force: bool = False):
    """Functionally verify that the local relay really splits traffic three ways.

    1) a non-listed domain must leave through the mode's ordinary exit:
       the residential upstream in identity-protection mode, otherwise the
       configured default exit;
    2) an AI domain must leave through the selected AI exit (Gemini dummy-key probe);
    3) a local-direct-list domain must take the direct branch.
    Returns (ok, reason_or_verified_summary).
    """
    r = cfg["relay"]
    routing = cfg.get("routing") or {}
    route_mode = str(routing.get("mode", "smart")).lower()
    default_exit = str(routing.get("default_exit", "gateway"))
    info, open_ = relay_status(cfg)
    if not open_ or info is None:
        return False, "本地分流服务未运行"
    local_url = "http://%s:%s" % (r["listen_host"], r["listen_port"])
    verify_key = "%s|%s|%s" % (report.get("ts"), info.get("pid"), int(info.get("uptime", 0)) // 8)
    now = time.time()
    with _DETECT_LOCK:
        c = _ROUTE_VERIFY_CACHE
        if not force and c.get("key") == verify_key and now - float(c.get("ts", 0)) < 12:
            return bool(c.get("ok")), str(c.get("msg", ""))
    # 1) default branch through the relay
    try:
        import httpx
        with httpx.Client(proxy=local_url, timeout=httpx.Timeout(8.0, connect=4.0), trust_env=False, verify=False) as c:
            rr = c.get("https://www.cloudflare.com/cdn-cgi/trace")
            if rr.status_code != 200:
                res = (False, "普通流量默认出口异常（HTTP %s）" % rr.status_code)
            else:
                td = _parse_trace(rr.text)
                if route_mode == "identity":
                    # In identity mode the ordinary/unknown branch deliberately
                    # uses the premium upstream; only audited media bypasses use
                    # the local gateway. Comparing it to report.gateway was the
                    # v2.3.2 bug that refused to enable a healthy relay.
                    expected_ip = str(report.get("ip") or "")
                    if expected_ip and td.get("ip") and td.get("ip") != expected_ip:
                        res = (False, "身份保护模式下未知公网流量未走优选出口")
                    else:
                        res = None
                elif default_exit == "gateway":
                    gw = report.get("gateway") or {}
                    if gw.get("ip") and td.get("ip") and td.get("ip") != gw.get("ip"):
                        res = (False, "普通流量出口与本地代理通道不一致")
                    else:
                        res = None
                else:
                    direct_ip = td.get("ip", "")
                    if not direct_ip:
                        res = (False, "普通流量直连出口未知")
                    else:
                        res = None
    except Exception as exc:
        res = (False, "默认出口转发异常：%s" % type(exc).__name__)
    if res is None:
        # 2) AI branch through the relay
        ai_local = _probe_ai_service(local_url, "gemini", 8.0)
        if ai_local.get("state") != "supported":
            res = (False, "AI 域名未正确走优选出口（Gemini 检测：%s）" % ai_local.get("state"))
        else:
            # 3) optional local/direct branch smoke test (HTTP 200/3xx expected)
            try:
                with httpx.Client(proxy=local_url, timeout=httpx.Timeout(8.0, connect=4.0), trust_env=False, verify=False) as c:
                    rb = c.get("https://www.baidu.com/", follow_redirects=False)
                    if rb.status_code >= 500:
                        res = (False, "本地直连分支异常（HTTP %s）" % rb.status_code)
                    else:
                        res = (True, "verified: default + ai-exit + direct-local")
            except Exception as exc:
                res = (False, "本地直连分支异常：%s" % type(exc).__name__)
    with _DETECT_LOCK:
        _ROUTE_VERIFY_CACHE.update(ts=time.time(), key=verify_key, ok=bool(res[0]), msg=res[1])
    return res


def probe_route(cfg: dict):
    """Status probe: checks relay, selected AI exit, AI availability & real split."""
    rcfg = cfg["relay"]
    info, open_ = relay_status(cfg)
    if not open_:
        return ("bad", "未连通", "本地分流服务未运行")
    if info is not None:
        # If our relay is serving an AI exit, make sure its config matches this process.
        actual_mode = info.get("ai_exit")
        want_mode = (cfg.get("routing") or {}).get("ai_exit", "upstream")
        if actual_mode and str(actual_mode) != str(want_mode):
            return ("bad", "未连通", "本地分流配置与实际不符")
        if str(actual_mode) == "upstream":
            want_up = "%s:%s" % (rcfg["upstream_host"], rcfg["upstream_port"])
            if str(info.get("upstream")) != want_up:
                return ("bad", "未连通", "本地分流配置与实际不符")
    rep = detect_exit(cfg, force=False)
    code, badge, detail = evaluate_exit_state(cfg, rep)
    if code != "ok":
        return ("bad", badge, detail)
    # Functional route verification only makes sense when our system proxy is active
    # or when the caller is the UI (which always wants proof the relay works).
    okr, why = verify_relay_routes(cfg, rep)
    if not okr:
        return ("bad", "未连通", why)
    if str(want_mode) == "direct":
        return ("ok", "直连可用", detail)
    return ("ok", "已连通", detail)


def get_route_report(cfg: dict, force: bool = False) -> dict:
    """UI helper: cached report with short human-readable lines."""
    return detect_exit(cfg, force=force)
