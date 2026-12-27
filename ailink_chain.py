# -*- coding: utf-8 -*-
"""Identity-aware Clash/Mihomo profile generation for mobile chaining (v1).

The module never prints, copies into reports, or embeds credentials in errors.
``base`` profiles contain private proxy credentials and must stay local.
"""
from __future__ import annotations

import copy
import ipaddress
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping

import yaml

import ailink_core

SCHEMA_VERSION = 1
VALID_MODES = ("daily", "identity")
RESIDENTIAL_NAME = "JP-Static"
NANO_SELECTOR = "🚀 节点选择"

# Pure media delivery CDNs that are already part of the built-in Google bundle.
# These are the only exact core domains that an identity profile may exempt.
APPROVED_CORE_MEDIA_BULK = ("googlevideo.com", "ytimg.com", "ggpht.com")
DEFAULT_BULK_BYPASS = APPROVED_CORE_MEDIA_BULK
# Older private base files were edited with a global text substitution that
# rewrote the word DIRECT even inside a domain name.  That produced an invalid
# Clash rule (and a different domain) for smartdnsdirect.com.  Repair only this
# known legacy artifact while copying the input; never persist changes back to
# the user's base file.
LEGACY_RULE_REPAIRS = (("smartdns🚀 节点选择.com", "smartdnsdirect.com"),)

ROUTE_DIRECT = "direct"
ROUTE_RESIDENTIAL = "residential"
ROUTE_NANO = "nano"
ROUTE_REJECT = "reject"


class ChainConfigError(ValueError):
    """A base profile or policy is unsafe / malformed. Never includes secrets."""


@dataclass(frozen=True)
class ServicePack:
    id: str
    name: str
    version: str
    priority: int
    modes: tuple[str, ...]
    domains: tuple[str, ...]
    shared_auth_domains: tuple[str, ...]
    shared_auth_modes: tuple[str, ...]
    note: str = ""


def _clean_domain(value: object) -> str:
    if not isinstance(value, str):
        raise ChainConfigError("域名必须是字符串")
    raw = value.strip().lower()
    if not raw or any(c in raw for c in " /\\@:#*?[]"):
        raise ChainConfigError("无效域名：%r" % (value,))
    raw = raw.rstrip(".")
    try:
        labels = raw.encode("idna").decode("ascii").split(".")
    except UnicodeError as exc:
        raise ChainConfigError("无效域名：%r" % (value,)) from exc
    if len(labels) < 2 or any(not x or len(x) > 63 for x in labels):
        raise ChainConfigError("无效域名：%r" % (value,))
    if any(not (x[0].isalnum() and x[-1].isalnum()) or any(not (c.isalnum() or c == "-") for c in x) for x in labels):
        raise ChainConfigError("无效域名：%r" % (value,))
    return ".".join(labels)


def _domains(values: Iterable[str]) -> tuple[str, ...]:
    seen: dict[str, None] = {}
    for value in values:
        seen.setdefault(_clean_domain(value), None)
    return tuple(seen)


def _mode_list(value: object, label: str) -> tuple[str, ...]:
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise ChainConfigError(label + " 必须是模式名称列表")
    bad = [x for x in value if x not in VALID_MODES]
    if bad:
        raise ChainConfigError(label + " 含未知模式：%s" % ", ".join(sorted(set(bad))))
    return tuple(dict.fromkeys(value))


def load_service_packs(path: str | Path | None = None) -> tuple[ServicePack, ...]:
    """Load the reviewed public service-pack registry (no credentials)."""
    source = Path(path) if path is not None else Path(__file__).with_name("profiles") / "service-packs.json"
    try:
        obj = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ChainConfigError("无法读取服务包注册表：%s" % source.name) from exc
    if not isinstance(obj, Mapping) or obj.get("schema_version") != SCHEMA_VERSION or not isinstance(obj.get("packs"), list):
        raise ChainConfigError("服务包注册表格式不受支持")
    packs: list[ServicePack] = []
    seen_ids: set[str] = set()
    for raw in obj["packs"]:
        if not isinstance(raw, Mapping):
            raise ChainConfigError("服务包条目必须是对象")
        try:
            pid = str(raw["id"])
            name = str(raw["name"])
            version = str(raw["version"])
            priority = int(raw["priority"])
            modes = _mode_list(raw["modes"], "modes")
            domains = _domains(raw.get("domains", []))
            shared = _domains(raw.get("shared_auth_domains", []))
            shared_modes = _mode_list(raw.get("shared_auth_modes", []), "shared_auth_modes")
            note = str(raw.get("note", ""))
        except KeyError as exc:
            raise ChainConfigError("服务包缺少字段：%s" % exc.args[0]) from exc
        if not pid or pid in seen_ids:
            raise ChainConfigError("服务包 id 缺失或重复：%r" % pid)
        if not domains and not shared:
            raise ChainConfigError("服务包 %s 不含域名" % pid)
        seen_ids.add(pid)
        packs.append(ServicePack(pid, name, version, priority, modes, domains, shared, shared_modes, note))
    return tuple(sorted(packs, key=lambda p: (-p.priority, p.id)))


def _rule_target(rule: str) -> str:
    if not isinstance(rule, str):
        raise ChainConfigError("rules 只能包含字符串")
    parts = rule.split(",")
    kind = parts[0].strip().upper()
    if kind in ("MATCH", "FINAL"):
        if len(parts) < 2:
            raise ChainConfigError("MATCH 规则缺少目标：%s" % rule)
        return parts[1].strip()
    if kind in ("AND", "OR", "NOT"):
        raise ChainConfigError("暂不支持逻辑组合规则，请先在基础配置中展开")
    if len(parts) < 3:
        raise ChainConfigError("规则格式不完整：%s" % rule)
    return parts[2].strip()


def _normalise_base(base: Mapping) -> dict:
    if not isinstance(base, Mapping):
        raise ChainConfigError("基础配置必须是 YAML 对象")
    cfg = copy.deepcopy(dict(base))
    if not isinstance(cfg.get("proxies"), list) or not cfg["proxies"]:
        raise ChainConfigError("基础配置缺少 proxies")
    names = []
    for p in cfg["proxies"]:
        if not isinstance(p, Mapping) or not p.get("name"):
            raise ChainConfigError("代理条目缺少 name")
        names.append(str(p["name"]))
    if len(set(names)) != len(names):
        raise ChainConfigError("proxies 中存在重名")
    if not isinstance(cfg.get("proxy-groups"), list) or not cfg["proxy-groups"]:
        raise ChainConfigError("基础配置缺少 proxy-groups")
    if not isinstance(cfg.get("rules"), list):
        raise ChainConfigError("基础配置缺少 rules")
    repaired_rules = []
    for rule in cfg["rules"]:
        if isinstance(rule, str):
            for old, new in LEGACY_RULE_REPAIRS:
                if old in rule:
                    rule = rule.replace(old, new)
        repaired_rules.append(rule)
    cfg["rules"] = repaired_rules
    return cfg


def build_profile(
    base: Mapping,
    mode: str,
    *,
    residential: str = RESIDENTIAL_NAME,
    selector: str = NANO_SELECTOR,
    packs: Iterable[ServicePack] | None = None,
    bulk_bypass: Iterable[str] | None = None,
) -> dict:
    """Build a new profile without modifying *base*.

    identity: reviewed media CDNs -> manually selected Nano; identity packs ->
    residential; original REJECT/DIRECT kept; every other public domain -> residential.
    daily: identity packs applicable to daily -> residential; approved pure media
    CDNs -> manual Nano selector; original subscription routing kept otherwise;
    it therefore favours speed over fail-safe coverage.
    """
    if mode not in VALID_MODES:
        raise ChainConfigError("mode 必须是 daily 或 identity")
    cfg = _normalise_base(base)
    groups = cfg["proxy-groups"]
    proxy_names = {str(p["name"]) for p in cfg["proxies"]}
    group_names = {str(g.get("name")) for g in groups if isinstance(g, Mapping) and g.get("name")}
    if residential not in proxy_names:
        raise ChainConfigError("基础配置中没有住宅代理 %s" % residential)
    if selector not in group_names:
        raise ChainConfigError("基础配置中没有主选择组 %s" % selector)
    if residential in group_names:
        raise ChainConfigError("住宅节点名与策略组名冲突")

    # The residential proxy must never be manually selectable as an ordinary exit.
    for g in groups:
        if not isinstance(g, Mapping) or not isinstance(g.get("proxies"), list):
            raise ChainConfigError("策略组格式不完整")
        if residential in g["proxies"]:
            g["proxies"] = [x for x in g["proxies"] if x != residential]
        if not g["proxies"]:
            raise ChainConfigError("策略组 %s 在移除住宅节点后为空" % g.get("name"))

    main = next(g for g in groups if g.get("name") == selector)
    if str(main.get("type", "select")).lower() != "select":
        raise ChainConfigError("主策略组 %s 必须是 select（手动选择）模式" % selector)
    nano_names = proxy_names - {residential}
    if residential in main["proxies"] or not any(x in nano_names or x in group_names - {selector} for x in main["proxies"]):
        raise ChainConfigError("主选择组必须只含 Nano 节点/分组，供手动选择与住宅拨号共用")
    # No group may transitively start the residential dialer: it was removed from all groups.
    static = next(p for p in cfg["proxies"] if p.get("name") == residential)
    static["dialer-proxy"] = selector

    cfg["mode"] = "rule"  # never rely on a previous GLOBAL/DIRECT selection
    if mode == "identity":
        # Prefer IPv4-only in the fail-safe profile; the residential leg is TCP HTTP.
        cfg["ipv6"] = False
        if isinstance(cfg.get("dns"), dict):
            cfg["dns"]["ipv6"] = False

    registry = tuple(packs) if packs is not None else load_service_packs()
    core = _domains(ailink_core.DEFAULT_AI_DOMAINS)
    bulk = _domains(DEFAULT_BULK_BYPASS if bulk_bypass is None else bulk_bypass)
    protected: list[str] = list(core)
    plain: list[str] = []
    for p in registry:
        if mode in p.modes:
            plain.extend(p.domains)
        if mode in p.shared_auth_modes:
            plain.extend(p.shared_auth_domains)
    protected.extend(plain)
    protected_set = set(protected)
    for b in bulk:
        if b in APPROVED_CORE_MEDIA_BULK:
            continue
        if any(x == b or x.endswith("." + b) for x in protected_set):
            raise ChainConfigError("bulk_bypass 的 %s 会覆盖身份域名，拒绝生成；只能豁免更具体的纯媒体子域" % b)

    # Rules injected by an earlier generation run are rebuilt, not duplicated.
    generated_bulk = {"DOMAIN-SUFFIX,%s,%s" % (d, selector) for d in bulk}
    original = [r for r in cfg["rules"] if _rule_target(r) != residential
                and r not in generated_bulk]
    identity_rules = ["DOMAIN-SUFFIX,%s,%s" % (d, residential) for d in _domains(protected)]
    # Pure media CDNs are exempt from the residential leg in both modes. Without
    # this they inherit the Google bundle and can saturate a shared residential
    # link, even in daily mode.
    identity_rules = [r for r in identity_rules if r.split(",")[1] not in set(bulk)]
    bulk_rules = ["DOMAIN-SUFFIX,%s,%s" % (d, selector) for d in bulk]
    if mode == "identity":
        kept = [r for r in original if _rule_target(r) in ("DIRECT",) or _rule_target(r).upper().startswith("REJECT")]
        cfg["rules"] = bulk_rules + identity_rules + kept + ["MATCH,%s" % residential]
        if not kept:
            # Receiving no DIRECT rules is legal, but warn via an explicit flag.
            cfg["x-ailink-warning"] = "base profile had no DIRECT/REJECT rules to preserve"
    else:
        # Original subscription rules (including its MATCH) are deliberately kept.
        cfg["rules"] = bulk_rules + identity_rules + original
        if not any(r.split(",")[0].strip().upper() in ("MATCH", "FINAL") for r in cfg["rules"]):
            raise ChainConfigError("daily 基础配置缺少 MATCH 兜底规则")
    return cfg


def serialise_profile(cfg: Mapping) -> str:
    return yaml.safe_dump(dict(cfg), allow_unicode=True, sort_keys=False, width=4096)


def write_profile(path: str | Path, cfg: Mapping) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(serialise_profile(cfg), encoding="utf-8", newline="\n")
    return target


def _host(value: str) -> str:
    return str(value).strip().lower().rstrip(".")


def explain_host(cfg: Mapping, host: str, *, residential: str = RESIDENTIAL_NAME, selector: str = NANO_SELECTOR) -> dict:
    """Return the first matching rule for a hostname without touching the network."""
    name = _host(host)
    try:
        ip = ipaddress.ip_address(name)
    except ValueError:
        ip = None
    for rule in cfg.get("rules", []):
        parts = [p.strip() for p in str(rule).split(",")]
        kind = parts[0].upper()
        if kind in ("MATCH", "FINAL"):
            target = parts[1]
            return _explain_result(name, rule, target, residential, selector)
        if len(parts) < 3:
            continue
        target, payload = parts[2], parts[1]
        matched = False
        if ip is None:
            if kind == "DOMAIN":
                matched = name == _host(payload)
            elif kind == "DOMAIN-SUFFIX":
                suffix = _host(payload)
                matched = name == suffix or name.endswith("." + suffix)
            elif kind == "DOMAIN-KEYWORD":
                matched = _host(payload) in name
            elif kind == "DOMAIN-REGEX":
                matched = False  # intentionally not evaluated; see diagnostics limitation
            elif kind in ("IP-CIDR", "IP-CIDR6", "GEOIP", "PROCESS-NAME", "RULE-SET"):
                matched = False
        else:
            if kind == "IP-CIDR" or kind == "IP-CIDR6":
                try:
                    matched = ip in ipaddress.ip_network(payload, strict=False)
                except ValueError:
                    matched = False
        if matched:
            return _explain_result(name, rule, target, residential, selector)
    return {"host": name, "matched": False, "rule": None, "target": None, "route": "unknown"}


def _explain_result(name: str, rule: str, target: str, residential: str, selector: str) -> dict:
    up = target.upper()
    if target == residential:
        route = ROUTE_RESIDENTIAL
    elif target == selector:
        route = ROUTE_NANO
    elif target in ("DIRECT", "PASS"):
        route = ROUTE_DIRECT
    elif up.startswith("REJECT"):
        route = ROUTE_REJECT
    else:
        route = "other"
    return {"host": name, "matched": True, "rule": rule, "target": target, "route": route}
