#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build private mobile profiles from a local Clash base without printing secrets.

Examples (from the repository root):
  python tools/build_mobile_profiles.py --input mobile/base.yaml --out-dir mobile/profiles
  python tools/build_mobile_profiles.py --input mobile/base.yaml --out-dir mobile/profiles --explain muse.ai auth.muse.ai unknown.example
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import ailink_chain as chain


def main(argv=None) -> int:
    # Explain output includes rule targets such as "🚀 节点选择".  Windows
    # consoles may default to GBK even when the repo/runtime prefers UTF-8.
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (LookupError, ValueError):
                pass
    parser = argparse.ArgumentParser(description="生成手机 Clash/Mihomo 身份保护与日常两套配置（私有 YAML 不会被打印）")
    parser.add_argument("--input", required=True, help="本地基础 YAML（含 Nano 节点和住宅代理，凭据不会输出）")
    parser.add_argument("--out-dir", required=True, help="输出目录；仓库内请使用已被 .gitignore 忽略的目录")
    parser.add_argument("--residential", default=chain.RESIDENTIAL_NAME, help="基础配置中的住宅代理名")
    parser.add_argument("--selector", default=chain.NANO_SELECTOR, help="手动选择 Nano 出口的主策略组")
    parser.add_argument("--packs", default=None, help="服务包 JSON；默认 profiles/service-packs.json")
    parser.add_argument("--bulk-bypass", action="append", default=None, help="可重复；身份模式下绕开住宅的纯媒体后缀（覆盖默认清单）")
    parser.add_argument("--mode", choices=("both", "identity", "daily"), default="both")
    parser.add_argument("--explain", nargs="+", metavar="HOST", help="离线解释这些域名在生成的身份配置中将命中哪条规则")
    args = parser.parse_args(argv)

    source = Path(args.input).expanduser().resolve()
    out_dir = Path(args.out_dir).expanduser().resolve()
    if out_dir == source.parent or out_dir == source:
        # Writing siblings is fine; writing over the input path is checked separately below.
        pass
    try:
        base = yaml.safe_load(source.read_text(encoding="utf-8"))
    except OSError as exc:
        print("无法读取基础配置：%s" % source.name, file=sys.stderr)
        return 2
    except yaml.YAMLError as exc:
        # PyYAML errors may quote source lines; do not echo them because input is private.
        print("基础配置不是有效 YAML（错误位置已隐藏以保护凭据）", file=sys.stderr)
        return 2
    packs = chain.load_service_packs(args.packs)
    modes = ("identity", "daily") if args.mode == "both" else (args.mode,)
    built: dict[str, dict] = {}
    try:
        for mode in modes:
            built[mode] = chain.build_profile(base, mode, residential=args.residential, selector=args.selector,
                                              packs=packs, bulk_bypass=args.bulk_bypass if args.bulk_bypass else None)
    except chain.ChainConfigError as exc:
        print("生成失败：%s" % exc, file=sys.stderr)
        return 2

    for mode, cfg in built.items():
        target = out_dir / ("%s.yaml" % mode)
        if target == source:
            print("拒绝覆盖输入的基础配置，请使用 --out-dir 指向新目录", file=sys.stderr)
            return 2
        chain.write_profile(target, cfg)
        # Never echo proxy names beyond generic counts, config content, or YAML parse details.
        rules = cfg["rules"]
        print("generated %-8s -> %s (rules=%d, mode=%s)" % (mode, target, len(rules), cfg["mode"]))

    if args.explain:
        cfg = built.get("identity")
        if cfg is None:
            cfg = chain.build_profile(base, "identity", residential=args.residential, selector=args.selector,
                                      packs=packs, bulk_bypass=args.bulk_bypass if args.bulk_bypass else None)
        for host in args.explain:
            result = chain.explain_host(cfg, host, residential=args.residential, selector=args.selector)
            print("%-32s -> %-12s %s" % (result["host"], result["route"], result["rule"] or "(no match)"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
