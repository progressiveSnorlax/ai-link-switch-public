# -*- coding: utf-8 -*-
"""Offline unit tests for AI Link Switch (no network calls, no real config)."""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import ailink_core as c


def base_cfg():
    return c.normalize_config({
        "relay": {
            "listen_host": "127.0.0.1", "listen_port": 17891,
            "upstream_host": "198.51.100.20", "upstream_port": 7085,
            "upstream_auth": "user:pass", "rules": ["example-ai.test"],
        },
        "expected_exit_ip": "203.0.113.10",
    })


def good_report():
    return {
        "ok": True, "ip": "203.0.113.10", "country_code": "ZZ", "country_name": "",
        "quality": "residential", "quality_label": "住宅/宽带 ISP", "risk_flags": [],
        "ai_enabled": True, "required": ["gemini", "openai"],
        "ai": {
            "gemini": {"state": "supported", "http": 400, "name": "Gemini"},
            "openai": {"state": "supported", "http": 401, "name": "ChatGPT"},
            "anthropic": {"state": "supported", "http": 401, "name": "Claude"},
        },
        "gateway": {"ip": "198.51.100.7", "loc": "ZZ"},
    }


def test_normalize_schema_and_migration():
    cfg = base_cfg()
    assert list(cfg.keys()) == ["relay", "expected_exit_ip", "gateway", "routing", "schema_version", "detection", "update", "ui", "probes", "proxy"]
    assert cfg["gateway"]["mixed_port"] == 65532
    assert cfg["gateway"]["mixed_host"] == "127.0.0.1"
    assert set(cfg["routing"]) == {"direct_domains", "ai_domains", "bypass_domains", "ai_exit", "default_exit", "mode"}
    assert cfg["routing"]["mode"] == "smart"
    assert cfg["routing"]["bypass_domains"] == ["googlevideo.com", "ytimg.com", "ggpht.com"]
    # base_cfg overrides relay.rules with one custom rule; defaults are 71 unique AI / 95 direct.
    clean = c.normalize_config({})
    assert len(clean["routing"]["ai_domains"]) == 71 and len(clean["routing"]["direct_domains"]) == 95
    assert len(c.DEFAULT_AI_DOMAINS) == len(set(c.DEFAULT_AI_DOMAINS)) == 71
    assert clean["schema_version"] == c.CONFIG_SCHEMA == 3
    assert "antigravity.google" in clean["routing"]["ai_domains"]
    assert {"muse.ai", "meta.com", "meta.ai"} <= set(clean["routing"]["ai_domains"])
    assert "example-ai.test" in cfg["routing"]["ai_domains"]
    assert "residential_domains" not in cfg["routing"]
    assert cfg["routing"]["ai_exit"] == "upstream" and cfg["routing"]["default_exit"] == "gateway"
    assert cfg["detection"]["required_services"] == ["gemini", "openai"]
    assert cfg["detection"]["block_flagged_exit"] is False
    # Close behavior: tray keep-alive by default; only disconnect_exit stops the split.
    assert cfg["ui"] == {"close_action": "tray"}
    assert c.normalize_config({"ui": {"close_action": "disconnect_exit"}})["ui"]["close_action"] == "disconnect_exit"
    assert c.normalize_config({"ui": {"close_action": "bogus"}})["ui"]["close_action"] == "tray"
    # v1.2 names are accepted as migration input but canonicalized to neutral names
    old = c.normalize_config({"relay": {"upstream_host": "198.51.100.20", "upstream_port": 1, "upstream_auth": "u:p"},
                              "routing": {"residential_domains": ["old-ai.test"], "residential_extra_domains": ["x.test"],
                                          "extra_residential_enabled": True}})
    assert old["routing"]["ai_domains"] == ["old-ai.test"]
    for dropped in ("residential_domains", "residential_extra_domains", "ai_extra_domains",
                    "ai_extra_enabled", "extra_residential_enabled"):
        assert dropped not in old["routing"]
    # unknown / experimental sections are dropped
    odd = c.normalize_config({"relay": {"upstream_auth": "u:p"}, "experimental_old": {"x": 1}})
    assert "experimental_old" not in odd and odd["gateway"]["mixed_port"] == 65532


def test_schema_migration_adds_antigravity_once_to_canonical_configs():
    legacy = c.normalize_config({
        "relay": {"upstream_host": "198.51.100.20", "upstream_port": 7085, "upstream_auth": "u:p"},
        "routing": {"ai_domains": ["gemini.google.com", "chatgpt.com"], "ai_exit": "upstream"}})
    # A v2.1.1/v2.1.0 config had no schema_version and a saved canonical list.
    assert legacy["schema_version"] == 3
    assert legacy["routing"]["ai_domains"] == ["gemini.google.com", "chatgpt.com", "antigravity.google", "muse.ai", "meta.com", "meta.ai"]
    assert legacy["relay"]["rules"] == legacy["routing"]["ai_domains"]
    # Reloading is idempotent.
    assert c.normalize_config(legacy)["routing"]["ai_domains"] == legacy["routing"]["ai_domains"]
    # Once migrated, an explicit removal is respected (the default is not re-added).
    legacy["routing"]["ai_domains"].remove("antigravity.google")
    assert "antigravity.google" not in c.normalize_config(legacy)["routing"]["ai_domains"]
    legacy["routing"]["ai_domains"].remove("muse.ai")
    assert "muse.ai" not in c.normalize_config(legacy)["routing"]["ai_domains"]


def test_schema_migration_leaves_custom_legacy_lists_alone():
    old = c.normalize_config({"relay": {"upstream_host": "198.51.100.20", "upstream_port": 1, "upstream_auth": "u:p"},
                              "routing": {"residential_domains": ["custom-ai.test"]}})
    assert old["schema_version"] == 3
    assert old["routing"]["ai_domains"] == ["custom-ai.test"]
    # A malformed schema value behaves like a pre-migration config and is repaired.
    broken = c.normalize_config({"schema_version": "oops", "routing": {"ai_domains": ["chatgpt.com"]}})
    assert broken["schema_version"] == 3 and {"antigravity.google", "muse.ai", "meta.com", "meta.ai"} <= set(broken["routing"]["ai_domains"])


def test_route_matrix_default_mode():
    s = c.RelayServer(base_cfg())
    U, D, G = "upstream", "direct", "gateway"
    cases = {
        "chatgpt.com": U, "api.openai.com": U, "ab.chatgpt.com": U,
        "gemini.google.com": U, "generativelanguage.googleapis.com": U, "antigravity.google": U,
        "muse.ai": U, "auth.muse.ai": U, "ai.meta.com": U, "auth.meta.com": U,
        "claude.ai": U, "example-ai.test": U, "sub.example-ai.test": U,
        "www.baidu.com": D, "api.deepseek.com": D, "www.qq.com": D,
        "www.google.com": U, "www.gstatic.com": U,
        "github.com": G, "example.org": G,
        "notopenai.com": G, "chatgpt.com.evil.example": G, "baidu.com.attacker.test": G,
    }
    for host, want in cases.items():
        assert s.route_for(host) == want, "%s -> %s expected %s" % (host, s.route_for(host), want)
    assert s.via_proxy("api.openai.com") is True and s.via_proxy("www.baidu.com") is False


def test_ai_exit_modes_and_local_direct():
    cfg = base_cfg()
    cfg["routing"]["ai_exit"] = "gateway"
    s = c.RelayServer(cfg)
    assert s.route_for("api.openai.com") == "gateway" and s.route_for("github.com") == "gateway"
    cfg["routing"]["ai_exit"] = "direct"
    s = c.RelayServer(cfg)
    assert s.route_for("api.openai.com") == "direct" and s.route_for("www.baidu.com") == "direct" and s.route_for("github.com") == "gateway"
    # User already able to reach AI directly: no dedicated upstream, no local proxy needed.
    home = c.normalize_config({"relay": {"upstream_host": "", "upstream_port": 0, "upstream_auth": ""},
                               "gateway": {"mixed_port": 0}, "detection": {"enabled": True}})
    assert home["routing"]["ai_exit"] == "direct" and home["routing"]["default_exit"] == "direct"
    hs = c.RelayServer(home)
    assert hs.up is None and hs.gateway is None
    for host in ("api.openai.com", "www.baidu.com", "github.com", "example.org"):
        assert hs.route_for(host) == "direct"
    assert c.probe_gateway(home)[0] == "idle"
    assert c._ai_exit_url(home) is None
    # Gateway-only mode still works without any dedicated upstream.
    lan = c.normalize_config({"relay": {"upstream_host": "", "upstream_auth": ""}, "gateway": {"mixed_port": 65532}})
    assert lan["routing"]["ai_exit"] == "upstream" or lan["routing"]["ai_exit"] == "gateway"
    ls = c.RelayServer(lan); assert ls.route_for("api.openai.com") == "gateway" and ls.up is None


def test_extra_sites_feature_is_removed():
    # Old configs may still contain the removed keys; they are ignored, never routed.
    cfg = c.normalize_config({
        "relay": {"upstream_host": "198.51.100.20", "upstream_port": 7085, "upstream_auth": "u:p"},
        "routing": {"ai_extra_domains": ["social.example"], "ai_extra_enabled": True,
                    "extra_residential_enabled": True}})
    assert "ai_extra_domains" not in cfg["routing"] and "ai_extra_enabled" not in cfg["routing"]
    s = c.RelayServer(cfg)
    assert not hasattr(s, "extra_rules")
    for host in ("social.example", "x.com", "twitter.com", "discord.com"):
        assert s.route_for(host) == "gateway", host
    assert not hasattr(c, "DEFAULT_AI_EXTRA_DOMAINS")


def test_identity_mode_defaults_unknown_to_premium_and_keeps_media_bypass():
    cfg = base_cfg()
    s = c.RelayServer(cfg)
    assert s.route_mode == "smart"
    assert s.route_for("muse.ai") == "upstream"
    assert s.route_for("brand-new-service.example") == "gateway"
    cfg["routing"]["mode"] = "identity"
    s = c.RelayServer(cfg)
    # Known AI and never-seen public hosts both prefer the premium exit.
    for host in ("muse.ai", "auth.meta.com", "brand-new-service.example", "login.unknown-idp.example"):
        assert s.route_for(host) == "upstream", host
    # Only explicit direct hosts and audited pure-media delivery bypass it.
    assert s.route_for("baidu.com") == "direct"
    for host in ("googlevideo.com", "rr1---sn.googlevideo.com", "i.ytimg.com", "yt3.ggpht.com"):
        assert s.route_for(host) == "gateway", host
    # Identity protection is never silently kept without a separate premium exit.
    cfg["routing"]["ai_exit"] = "gateway"
    assert c.normalize_config(cfg)["routing"]["mode"] == "smart"
    no_up = base_cfg(); no_up["relay"]["upstream_host"] = ""
    assert c.normalize_config(no_up)["routing"]["mode"] == "smart"


def test_smart_mode_media_bypass_and_private_literals_are_never_premium():
    # Regression: pure-media CDNs are an explicit bypass even in daily smart mode.
    cfg = base_cfg()
    s = c.RelayServer(cfg)
    for host in ("googlevideo.com", "rr1---sn.googlevideo.com", "i.ytimg.com", "yt3.ggpht.com"):
        route, cls = s._classify(host)
        assert (route, cls) == ("gateway", "default"), (host, route, cls)
    # Regular AI still uses the premium exit, and an unknown public host still
    # follows the default exit in smart mode.
    assert s.route_for("api.openai.com") == "upstream"
    assert s.route_for("brand-new-service.example") == "gateway"
    # Regression: literal loopback / RFC1918 / link-local / CGNAT targets must
    # stay direct under BOTH modes and must never enter the paid upstream.
    literals = ("localhost", "printer.local", "router.home.arpa", "127.0.0.1", "127.1.2.3",
                "10.1.2.3", "172.16.5.4", "192.168.1.1", "169.254.1.2", "100.64.1.2",
                "[::1]", "fe80::1", "fc00::1234")
    for mode in ("smart", "identity"):
        cfg["routing"]["mode"] = mode
        s = c.RelayServer(cfg)
        for host in literals:
            assert s.route_for(host) == "direct", (mode, host)
            assert s.classify_for(host) == "direct", (mode, host)
        # Public look-alikes and real domains are unaffected.
        assert s.route_for("8.8.8.8") == ("gateway" if mode == "smart" else "upstream")
        assert s.route_for("notlocalhost.com") == ("gateway" if mode == "smart" else "upstream")


def test_classify_ai():
    assert c._classify_ai("gemini", 403, '{"error":{"details":[{"reason":"LOCATION_NOT_SUPPORTED"}]}} User location is not supported for the API use.') == "blocked"
    assert c._classify_ai("gemini", 400, '{"error":{"message":"API key not valid. Please pass a valid API key.","status":"INVALID_ARGUMENT","details":[{"reason":"API_KEY_INVALID"}]}}') == "supported"
    assert c._classify_ai("openai", 403, '{"error":{"code":"unsupported_country_region_territory","message":"Country, region, or territory not supported"}}') == "blocked"
    assert c._classify_ai("openai", 401, '{"error":{"message":"Incorrect API key provided","code":"invalid_api_key"}}') == "supported"
    assert c._classify_ai("anthropic", 403, '{"error":{"type":"forbidden","message":"Request not allowed"}}') == "unknown"
    assert c._classify_ai("gemini", 500, "internal error") == "unknown"
    assert c._classify_ai("unknown-service", 200, "ok") == "unknown"


def test_classify_exit():
    assert c._classify_exit({"ok": True})[0] == "residential"
    assert c._classify_exit({"ok": True, "mobile": True})[:2] == ("mobile", "移动网络")
    assert c._classify_exit({"ok": True, "hosting": True})[0] == "flagged"
    q, label, flags = c._classify_exit({"ok": True, "proxy": True, "hosting": False})
    assert q == "flagged" and "代理标记" in flags
    assert c._classify_exit({"ok": False})[0] == "unknown"


def test_evaluate_exit_state():
    cfg = base_cfg()
    good = good_report()
    assert c.evaluate_exit_state(cfg, good) == ("ok", "可用", "ZZ · 203.0.113.10 · 住宅宽带 · AI 3/3 可用")
    no = copy.deepcopy(good); no["ok"] = False
    assert c.evaluate_exit_state(cfg, no)[:2] == ("bad", "未连通") and "优选出口" in c.evaluate_exit_state(cfg, no)[2]
    badip = copy.deepcopy(good); badip["ip"] = "192.0.2.99"
    st = c.evaluate_exit_state(cfg, badip)
    assert st[0] == "bad" and st[1] == "不可用" and "出口 IP 异常" in st[2]
    blocked = copy.deepcopy(good); blocked["ai"]["gemini"] = {"state": "blocked", "name": "Gemini"}
    st = c.evaluate_exit_state(cfg, blocked)
    assert st[:2] == ("bad", "不可用") and "服务不可用：Gemini" in st[2]
    # Factual IP traits do not block by default: premium hosting/ISP proxies are allowed.
    flagged = copy.deepcopy(good); flagged["quality"] = "flagged"; flagged["risk_flags"] = ["代理标记", "机房/托管"]
    st = c.evaluate_exit_state(cfg, flagged)
    assert st[:2] == ("ok", "可用") and "机房/代理" in st[2]
    strict = copy.deepcopy(cfg); strict["detection"]["block_flagged_exit"] = True
    st = c.evaluate_exit_state(strict, flagged)
    assert st[:2] == ("bad", "有标记") and "机房/托管" in st[2]
    # Mobile is allowed and labelled factually.
    mob = copy.deepcopy(good); mob["quality"] = "mobile"
    st = c.evaluate_exit_state(cfg, mob); assert st[0] == "ok" and "移动网络" in st[2]
    # Unknown AI responses are not fatal unless strict mode is requested.
    odd = copy.deepcopy(good); odd["ai"]["openai"] = {"state": "unknown", "name": "ChatGPT"}
    assert c.evaluate_exit_state(cfg, odd)[0] == "ok"
    strict_ai = copy.deepcopy(cfg); strict_ai["detection"]["block_on_unknown_ai"] = True
    st = c.evaluate_exit_state(strict_ai, odd)
    assert st[:2] == ("bad", "不可用") and "ChatGPT" in st[2]
    # Detection switch off.
    offcfg = copy.deepcopy(cfg); offcfg["detection"]["enabled"] = False
    offrep = copy.deepcopy(good); offrep["ai_enabled"] = False; offrep["ai"] = {}
    st = c.evaluate_exit_state(offcfg, offrep); assert st[0] == "ok" and "AI 检测未开启" in st[2]


def test_full_precheck_all_paths():
    cfg = base_cfg()
    orig_gateway, orig_detect = c.probe_gateway, c.detect_exit
    try:
        c.probe_gateway = lambda _cfg: ("down", "未连接", "未检测到本地代理通道，请先连接")
        c.detect_exit = lambda _cfg, force=False: dict(good_report())
        ok, msg = c.full_precheck(cfg)
        assert ok is False and "本地代理通道" in msg
        c.probe_gateway = lambda _cfg: ("ok", "已连接", "ok")
        ok, msg = c.full_precheck(cfg); assert ok is True and msg == ""
        blocked = good_report(); blocked["ai"]["gemini"] = {"state": "blocked", "name": "Gemini"}
        c.detect_exit = lambda _cfg, force=False: blocked
        ok, msg = c.full_precheck(cfg); assert ok is False and "Gemini" in msg and "已拒绝开启" in msg
        failed = good_report(); failed["ok"] = False
        c.detect_exit = lambda _cfg, force=False: failed
        ok, msg = c.full_precheck(cfg); assert ok is False and "优选出口连接失败" in msg
        wrong = good_report(); wrong["ip"] = "192.0.2.1"
        c.detect_exit = lambda _cfg, force=False: wrong
        ok, msg = c.full_precheck(cfg); assert ok is False and "优选出口 IP 异常" in msg
        flagged = good_report(); flagged["quality"] = "flagged"; flagged["risk_flags"] = ["代理标记"]
        c.detect_exit = lambda _cfg, force=False: flagged
        ok, msg = c.full_precheck(cfg); assert ok is True    # permissive default: pass, traits shown in UI
        strict = copy.deepcopy(cfg); strict["detection"]["block_flagged_exit"] = True
        ok, msg = c.full_precheck(strict); assert ok is False and "带有标记" in msg
        # Direct-only profile: gateway is not required at all.
        home = c.normalize_config({"relay": {"upstream_host": "", "upstream_auth": ""}, "gateway": {"mixed_port": 0},
                                   "expected_exit_ip": "203.0.113.10", "detection": {"enabled": True}})
        c.probe_gateway = lambda _cfg: (_ for _ in ()).throw(AssertionError("gateway must not be probed for direct-only profile"))
        c.detect_exit = lambda _cfg, force=False: dict(good_report())
        ok, msg = c.full_precheck(home); assert ok is True and msg == ""
    finally:
        c.probe_gateway, c.detect_exit = orig_gateway, orig_detect


def test_ports_and_proxy_label():
    cfg = base_cfg()
    assert c.proxy_label(cfg) == "127.0.0.1:17891"
    assert c.port_open("127.0.0.1", 0) is False and c._pick_free_port("127.0.0.1") > 0
    assert c.relay_status({"relay": {"listen_host": "127.0.0.1", "listen_port": 0}})[1] is False
    good = "127.0.0.1:17891"
    assert c._server_matches_relay(good, cfg)
    assert c._server_matches_relay("http=127.0.0.1:17891;https=127.0.0.1:17891", cfg)
    assert not c._server_matches_relay("127.0.0.1:65532", cfg)
    assert not c._server_matches_relay("socks=127.0.0.1:17891", cfg)
    assert not c._server_matches_relay("", cfg)


def main():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for fn in tests:
        fn()
        print("PASS", fn.__name__)
    print("ALL %d TESTS PASSED" % len(tests))


if __name__ == "__main__":
    main()
