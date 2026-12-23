#!/usr/bin/env python3
"""生成山东联通优化直播专列表 iptv.txt，并置顶注入全部 TVBox 配置。

线路库：tovelomomo/nas-iptv-deliverable 的 seed/catalog.json（ffmpeg 实测：
successes / failures / latency / 分辨率 / 码率）。
频道：山东 + 央视 + 卫视 + 稳定影视剧场。
线路口径：failures=0、successes>=7、剔除组播/运营商内网站点、收费广告壳，
优先广电与大厂 CDN（跨网稳定，适配山东联通宽带）。

用法：
  python scripts/build_iptv.py                 # 拉取上游 catalog.json，生成 iptv.txt
  python scripts/build_iptv.py --apply         # 同时把 iptv.txt 置顶进 10 份配置
  python scripts/build_iptv.py --catalog f.json --out iptv.txt --apply
"""
import argparse
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

CATALOG_URL = ("https://raw.githubusercontent.com/tovelomomo/nas-iptv-deliverable/"
               "main/seed/catalog.json")
PAGES_BASE = os.getenv("IPTV_PAGES_BASE", "https://dimogu.github.io/tvbox-merged/")
IPTV_LIST = "iptv.txt"
IPTV_LIST_URL = PAGES_BASE + IPTV_LIST
IPTV_ENTRY = "山东联通 · 央视卫视影视"
OLD_LIST_URL = PAGES_BASE + "live-henan.m3u"

# 山东联通公网下不可播或跨网极不稳的地址：私有网段、河南本地运营商单播、
# 组播/内网 RTP、占位域名
BAD_HOST = re.compile(
    r"(?:^10\.|^192\.168\.|^172\.(?:1[6-9]|2\d|3[01])\.|^127\.|"
    r"^111\.61\.236\.|^61\.136\.172\.|^182\.150\.23\.|^101\.27\.16\.|"
    r"^183\.11\.239\.|^220\.228\.38\.16|^example\.com|^your-server)", re.I)
BAD_PATH = re.compile(r"/(?:rtp|udp|rtsp)/|/239\.", re.I)
AD_RX = re.compile(
    r"收费|付费|会员|加群|客服|扫码|二维码|推广|广告|福利|试看|秒杀|购买|下单|"
    r"关注公众号|公众号|下载APP|充值|解锁|激活码|加盟|代理", re.I)
AD_URL = re.compile(
    r"vip_notice|/notice|guanggao|/ads?/|/adv/|advert|pay\.|/buy|jiameng|"
    r"tuiguang|/gg/|qrcode|shikan|/trial", re.I)

# 广电 / 大厂 CDN：全国跨网稳定，山东联通友好
GOOD_CDN = (
    "cmsrict.com", "gitv.tv", "mgtv.com", "hljtv.com", "gztv.com", "nbs.cn",
    "cztvcloud.com", "cgtn.com", "shaoxing.com.cn", "hebtv.com", "fanmingming",
    "pages.dev",
)

FILM_KW = ("电影", "剧场", "影视", "电视剧", "影院", "CCTV-6")
SD_KW = ("山东", "齐鲁")

CONFIGS = [
    "tvbox.json", "tvbox-lite.json", "tvbox-network.json", "tvbox-home.json",
    "tvbox-full-homefirst.json", "tvbox-lite-homefirst.json",
    "tvbox-network-homefirst.json", "tvbox-quality.json", "tvbox-cn-fast.json",
    "tvbox-stable7.json",
]


def load_catalog(path):
    if path:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    req = urllib.request.Request(CATALOG_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def line_ok(ln):
    u = str(ln.get("url") or "").strip()
    if not u.startswith(("http://", "https://")):
        return False
    host = u.split("/", 3)[2].split(":")[0]
    if BAD_HOST.search(host) or BAD_PATH.search(u):
        return False
    if (ln.get("failures") or 0) > 0 or (ln.get("successes") or 0) < 7:
        return False
    if AD_RX.search(str(ln.get("title") or "")) or AD_URL.search(u):
        return False
    return True


def line_rank(ln):
    host = ln["url"].split("/", 3)[2].split(":")[0]
    cdn = 0 if any(g in host for g in GOOD_CDN) else 1
    return (cdn, -(ln.get("successes") or 0), ln.get("latency") or 99,
            -(ln.get("height") or 0))


def select(cat, max_lines=4):
    groups = {"山东": [], "央视": [], "卫视": [], "影视剧场": []}
    seen = set()
    for it in cat.get("live", []):
        name, src_group = it["name"], it["group"]
        lines = sorted([ln for ln in it["lines"] if line_ok(ln)], key=line_rank)
        if not lines or name in seen:
            continue
        if src_group == "央视":
            g = "央视"
        elif src_group == "卫视" or any(k in name for k in SD_KW):
            g = "山东" if any(k in name for k in SD_KW) else "卫视"
        elif any(k in name for k in FILM_KW):
            g = "影视剧场"
        else:
            continue
        seen.add(name)
        groups[g].append((name, [ln["url"] for ln in lines[:max_lines]]))
    return groups


def render(groups):
    out = []
    for g in ("山东", "央视", "卫视", "影视剧场"):
        if not groups[g]:
            continue
        out.append(f"{g},#genre#")
        for name, urls in groups[g]:
            for i, u in enumerate(urls, 1):
                out.append(f"{name if i == 1 else name + '·' + str(i)},{u}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def inject_configs():
    entry = {"name": IPTV_ENTRY, "type": "0", "url": IPTV_LIST_URL}
    common.client_compat(entry, "live")
    changed = 0
    for cfg in CONFIGS:
        if not os.path.exists(cfg):
            continue
        d = common.load_json(cfg, {}) or {}
        lives = d.get("lives") or []
        # 移除 fork 遗留的旧河南专列表与所有历史域名的 iptv.txt 条目，
        # 去重（山东台自建专列表 live-shandong.m3u 保留）
        out = [g for g in lives
               if str(g.get("url") or "") != OLD_LIST_URL
               and not str(g.get("url") or "").endswith("/iptv.txt")
               and g.get("name") != IPTV_ENTRY]
        seen = set()
        dedup = []
        for g in out:
            u = str(g.get("url") or "")
            if u in seen:
                continue
            seen.add(u)
            dedup.append(g)
        dedup.insert(0, entry)
        d["lives"] = dedup
        if isinstance(d.get("_meta"), dict):
            d["_meta"]["lives"] = len(dedup)
        if common.write_json(cfg, d, skip_unchanged=True):
            changed += 1
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", help="本地 catalog.json；缺省从 GitHub 拉取")
    ap.add_argument("--out", default=IPTV_LIST)
    ap.add_argument("--max-lines", type=int, default=4)
    ap.add_argument("--apply", action="store_true", help="置顶注入全部配置")
    args = ap.parse_args()

    old = open(args.out, encoding="utf-8").read() if os.path.exists(args.out) else ""
    groups = select(load_catalog(args.catalog), args.max_lines)
    text = render(groups)
    if not text.strip().startswith("山东,#genre#"):
        raise SystemExit("筛选结果为空，保留上一版 iptv.txt，绝不覆盖")
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)

    # 同步到 Pages 镜像目录（若由 health.py 先建好）
    if os.path.isdir("site"):
        with open(os.path.join("site", IPTV_LIST), "w", encoding="utf-8") as f:
            f.write(text)

    stat = {g: len(v) for g, v in groups.items()}
    info = {"out": args.out, "channels": stat,
            "total_channels": sum(stat.values()),
            "total_lines": sum(1 for l in text.splitlines()
                               if "," in l and l.split(",", 1)[1].startswith("http"))}
    if args.apply:
        info["configs_updated"] = inject_configs()
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
