# -*- coding: utf-8 -*-
"""Offline tests for identity-aware mobile profile generation (no network, fake secrets)."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ailink_chain as ch

SECRET = "unit-test-placeholder-not-a-credential"


def fixture():
    return {
        "mixed-port": 7890,
        "mode": "global",
        "ipv6": True,
        "dns": {"enable": True, "ipv6": True, "enhanced-mode": "fake-ip", "nameservers": ["223.5.5.5"]},
        "proxies": [
            {"name": "Nano-A", "type": "vless", "server": "a.invalid", "port": 443, "uuid": SECRET},
            {"name": "Nano-B", "type": "tuic", "server": "b.invalid", "port": 443, "password": SECRET},
            {"name": ch.RESIDENTIAL_NAME, "type": "http", "server": "198.51.100.20", "port": 7085,
             "username": "unit-user", "password": SECRET, "dialer-proxy": "♻️ 自动选择"},
        ],
        "proxy-groups": [
            {"name": ch.NANO_SELECTOR, "type": "select", "proxies": ["♻️ 自动选择", "Nano-A", "Nano-B", ch.RESIDENTIAL_NAME]},
            {"name": "♻️ 自动选择", "type": "url-test", "proxies": ["Nano-A", "Nano-B", ch.RESIDENTIAL_NAME], "url": "https://www.gstatic.com/generate_204"},
        ],
        "rules": [
            "DOMAIN-SUFFIX,google.com,%s" % ch.NANO_SELECTOR,
            "DOMAIN-SUFFIX,muse.ai,%s" % ch.NANO_SELECTOR,
            "DOMAIN-SUFFIX,facebook.com,%s" % ch.NANO_SELECTOR,
            "DOMAIN-SUFFIX,baidu.com,DIRECT",
            "DOMAIN-SUFFIX,ads.invalid,REJECT",
            "IP-CIDR,127.0.0.0/8,DIRECT,no-resolve",
            "IP-CIDR,203.0.113.9/32,%s,no-resolve" % ch.NANO_SELECTOR,
            "MATCH,%s" % ch.NANO_SELECTOR,
        ],
    }


def test_identity_core_contract():
    base = fixture()
    before = copy.deepcopy(base)
    cfg = ch.build_profile(base, "identity")
    assert base == before, "input profile must not be mutated"
    p = next(x for x in cfg["proxies"] if x["name"] == ch.RESIDENTIAL_NAME)
    assert p["dialer-proxy"] == ch.NANO_SELECTOR
    assert p["password"] == SECRET and p["username"] == "unit-user"
    assert cfg["mode"] == "rule" and cfg["ipv6"] is False and cfg["dns"]["ipv6"] is False
    main = next(g for g in cfg["proxy-groups"] if g["name"] == ch.NANO_SELECTOR)
    assert main["type"] == "select" and ch.RESIDENTIAL_NAME not in main["proxies"]
    assert {"Nano-A", "Nano-B", "♻️ 自动选择"} <= set(main["proxies"])
    auto = next(g for g in cfg["proxy-groups"] if g["name"] == "♻️ 自动选择")
    assert auto["type"] == "url-test" and ch.RESIDENTIAL_NAME not in auto["proxies"]


def route(cfg, host):
    r = ch.explain_host(cfg, host)
    return r["route"], r["target"]


def test_identity_fail_safe_and_packs():
    cfg = ch.build_profile(fixture(), "identity")
    for host in ("muse.ai", "auth.muse.ai", "applink.muse.ai", "ai.meta.com", "auth.meta.com"):
        assert route(cfg, host)[0] == ch.ROUTE_RESIDENTIAL, host
    for host in ("facebook.com", "www.facebook.com", "instagram.com", "static.xx.fbcdn.net"):
        assert route(cfg, host) == (ch.ROUTE_RESIDENTIAL, ch.RESIDENTIAL_NAME), host
    # Unknown public domains, including a service not yet in any list, fail safe.
    for host in ("unknown-ai-startup.example", "www.unknown-ai-startup.example", "newregion.example"):
        r = ch.explain_host(cfg, host)
        assert r["rule"] == "MATCH,%s" % ch.RESIDENTIAL_NAME and r["route"] == ch.ROUTE_RESIDENTIAL
    for host in ("chatgpt.com", "gemini.google.com", "antigravity.google", "claude.ai"):
        assert route(cfg, host)[0] == ch.ROUTE_RESIDENTIAL


def test_identity_direct_reject_and_manual_bulk():
    cfg = ch.build_profile(fixture(), "identity")
    assert route(cfg, "www.baidu.com") == (ch.ROUTE_DIRECT, "DIRECT")
    assert route(cfg, "ads.invalid") == (ch.ROUTE_REJECT, "REJECT")
    # A manually selected Nano outbound remains the bulk media path. The static
    # proxy dials through the same selector, so changing it moves both legs.
    for host in ("rr1.googlevideo.com", "i.ytimg.com", "lh3.ggpht.com"):
        assert route(cfg, host) == (ch.ROUTE_NANO, ch.NANO_SELECTOR), host
    rules = cfg["rules"]
    assert not any(r == "DOMAIN-SUFFIX,googlevideo.com,%s" % ch.RESIDENTIAL_NAME for r in rules)
    assert rules[-1] == "MATCH,%s" % ch.RESIDENTIAL_NAME
    # Explicitly configured additional media suffix is honored.
    cfg2 = ch.build_profile(fixture(), "identity", bulk_bypass=[*ch.DEFAULT_BULK_BYPASS, "video.example-cdn.invalid"])
    assert route(cfg2, "x.video.example-cdn.invalid") == (ch.ROUTE_NANO, ch.NANO_SELECTOR)


def test_daily_keeps_subscription_rules_but_adds_identity_domains():
    cfg = ch.build_profile(fixture(), "daily")
    for host in ("muse.ai", "auth.muse.ai", "ai.meta.com", "chatgpt.com", "google.com"):
        assert route(cfg, host) == (ch.ROUTE_RESIDENTIAL, ch.RESIDENTIAL_NAME), host
    # Approved pure-media CDNs bypass the residential leg in daily mode too.
    for host in ("rr1.googlevideo.com", "i.ytimg.com", "lh3.ggpht.com"):
        assert route(cfg, host) == (ch.ROUTE_NANO, ch.NANO_SELECTOR), host
    assert not any(r.endswith(",%s" % ch.RESIDENTIAL_NAME) and any(d in r for d in ch.DEFAULT_BULK_BYPASS)
                   for r in cfg["rules"])
    # Original subscription routing stays: unknown and explicitly listed sites use Nano.
    assert route(cfg, "www.unknown-ai-startup.example") == (ch.ROUTE_NANO, ch.NANO_SELECTOR)
    assert route(cfg, "www.facebook.com") == (ch.ROUTE_NANO, ch.NANO_SELECTOR)
    assert route(cfg, "www.baidu.com") == (ch.ROUTE_DIRECT, "DIRECT")
    assert cfg["mode"] == "rule" and cfg["ipv6"] is True
    p = next(x for x in cfg["proxies"] if x["name"] == ch.RESIDENTIAL_NAME)
    assert p["dialer-proxy"] == ch.NANO_SELECTOR


def test_idempotent_and_no_rule_duplicates():
    for mode in ("identity", "daily"):
        once = ch.build_profile(fixture(), mode)
        twice = ch.build_profile(once, mode)
        assert once == twice, mode
        assert len(twice["rules"]) == len(set(twice["rules"])), mode


def test_legacy_mangled_smartdns_rule_is_repaired_without_mutating_base():
    bad_domain = "smartdns🚀 节点选择.com"
    base = fixture()
    base["rules"].insert(0, "DOMAIN-SUFFIX,%s,%s" % (bad_domain, ch.NANO_SELECTOR))
    before = copy.deepcopy(base)

    daily = ch.build_profile(base, "daily")
    assert base == before
    assert all(bad_domain not in r for r in daily["rules"])
    assert route(daily, "smartdnsdirect.com") == (ch.ROUTE_NANO, ch.NANO_SELECTOR)
    # Running the generator again must stay idempotent after the repair.
    assert ch.build_profile(daily, "daily") == daily

    identity = ch.build_profile(base, "identity")
    assert base == before
    assert all(bad_domain not in r for r in identity["rules"])
    assert route(identity, "smartdnsdirect.com")[0] == ch.ROUTE_RESIDENTIAL
    assert ch.build_profile(identity, "identity") == identity


def test_invalid_base_and_bulk_descendant():
    for mutator in (
        lambda c: c["proxies"].append(dict(c["proxies"][0])),
        lambda c: next(g for g in c["proxy-groups"] if g["name"] == ch.NANO_SELECTOR).update(type="url-test"),
        lambda c: next(g for g in c["proxy-groups"] if g["name"] == ch.NANO_SELECTOR).update(proxies=[ch.RESIDENTIAL_NAME]),
        lambda c: c["rules"].append("AND,((DOMAIN,a.invalid),(PORT,443)),DIRECT"),
    ):
        cfg = fixture()
        mutator(cfg)
        try:
            ch.build_profile(cfg, "identity")
        except ch.ChainConfigError:
            pass
        else:
            raise AssertionError("unsafe base accepted")
    for mode in ("identity", "daily"):
        candidates = ("meta.com", "google.com", "muse.ai")
        if mode == "identity":
            candidates += ("facebook.com",)  # shared social auth is identity-only
        for bulk in candidates:
            try:
                ch.build_profile(fixture(), mode, bulk_bypass=[bulk])
            except ch.ChainConfigError:
                pass
            else:
                raise AssertionError("bulk bypass stole identity domain: " + mode + "/" + bulk)
    # A more specific pure-media subdomain may be exempted from a broader pack.
    cfg = ch.build_profile(fixture(), "identity", bulk_bypass=[*ch.DEFAULT_BULK_BYPASS, "video.xx.fbcdn.net"])
    assert route(cfg, "video.xx.fbcdn.net") == (ch.ROUTE_NANO, ch.NANO_SELECTOR)
    assert route(cfg, "static.xx.fbcdn.net") == (ch.ROUTE_RESIDENTIAL, ch.RESIDENTIAL_NAME)


def test_registry_and_serialisation_offline():
    packs = ch.load_service_packs()
    meta = next(p for p in packs if p.id == "meta-muse")
    assert "muse.ai" in meta.domains and "meta.com" in meta.domains and "facebook.com" in meta.shared_auth_domains
    assert meta.shared_auth_modes == ("identity",)
    cfg = ch.build_profile(fixture(), "identity")
    text = ch.serialise_profile(cfg)
    roundtrip = yaml.safe_load(text)
    assert roundtrip == cfg
    assert SECRET in text  # local output keeps credential verbatim for Clash; tests never print it
    assert repr(ch.ChainConfigError("示例错误")) == "ChainConfigError('示例错误')"


def main():
    tests = [v for k, v in globals().items() if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
        print("ok", t.__name__)
    print("ALL %d CHAIN PROFILE TESTS PASSED" % len(tests))


if __name__ == "__main__":
    main()
