#!/usr/bin/env python3
"""生成山东联通优化直播专列表 iptv.txt / live-shandong.m3u，并置顶注入全部配置。

线路库：以用户实测能播的公开聚合源 clun.top/lib/iptv.m3u 为主（每日实时拉取），
频道：山东 + 央视 + 卫视 + 稳定影视剧场。
线路口径：
  - 剥离 TVBox 专用 $LR...『线路N』备注后缀，只留纯 URL；
  - 首选移动 EPG 单播（112.123.243.37:50085/tsfile/live/…，全国可达，
    覆盖 CCTV1-15 / 主要卫视 / 山东卫视，山东联通实测可播）；
  - 其次已验证可播的国内广电商用 CDN（百视通 / 华数 / cgtn / 虎牙等）；
  - 剔除 IPv6 字面量、组播内网、私有网段、跨网极差的外省广电 CDN 与裸 IP、
    收费广告壳。
频道名统一 CCTV1 -> CCTV-1，与历史专列表保持一致。

用法：
  python scripts/build_iptv.py                 # 拉取上游，生成 iptv.txt + live-shandong.m3u
  python scripts/build_iptv.py --apply         # 同时把 iptv.txt 置顶进 10 份配置
  python scripts/build_iptv.py --source f.m3u --out iptv.txt --apply
"""
import argparse
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common

SOURCE_URL = os.getenv("IPTV_SOURCE_URL", "https://clun.top/lib/iptv.m3u")
PAGES_BASE = os.getenv("IPTV_PAGES_BASE", "https://dimogu.github.io/tvbox-merged/")
IPTV_LIST = "iptv.txt"
IPTV_LIST_URL = PAGES_BASE + IPTV_LIST
SD_LIST = "live-shandong.m3u"
SD_LIST_URL = PAGES_BASE + SD_LIST
IPTV_ENTRY = "山东联通 · 央视卫视影视"
SD_ENTRY = "山东台 · 自建校验"
OLD_LIST_URLS = (PAGES_BASE + "live-henan.m3u", PAGES_BASE + "live-shandong.m3u")

# 移动 EPG 单播：全国可达，山东联通实测首选
EPG_HOST = "112.123.243.37"
GOOD_CDN = (
    "bp-resource-dfl.bestv.cn", "ali-m-l.cztv.com", "ali-xwl.cztv.com",
    "l.cztvcloud.com", "lunbo.ottiptv.cc", "stream2.jlntv.cn",
    "event.pull.hebtv.com", "livessws.hnntv.cn", "srs.iyb983.cn",
    "cgtn.com", "gmxw.7766.org",
)

# 跨网不可播 / 极不稳：IPv6 字面量、私有网段、外省广电 CDN、裸 IP 单播、
# 境外源、占位域名。这些在山东联通下常一直转圈，直接剔除而非排后。
BAD_HOST = re.compile(
    r"(?:^\[|^10\.|^192\.168\.|^172\.(?:1[6-9]|2\d|3[01])\.|^127\.|"
    r"^cmsrict\.com$|^shangyan-livod-cdn\.|^yncbn\.ks-cdn\.gitv\.tv$|"
    r"^120\.76\.248\.139$|^63\.141\.230\.178$|^221\.226\.51\.220$|"
    r"^219\.145\.59\.166$|^113\.90\.154\.189$|^61\.138\.99\.166$|"
    r"^36\.136\.38\.87$|^58\.56\.162\.102$|^124\.90\.45\.52$|"
    r"^120\.198\.95\.220$|^114\.241\.110\.52$|^219\.147\.245\.238$|"
    r"^120\.238\.84\.45$|^222\.223\.41\.27$|^222\.90\.21\.30$|"
    r"^121\.57\.88\.206$|^183\.94\.146\.79$|^27\.129\.145\.110$|"
    r"^124\.165\.251\.82$|^49\.70\.189\.165$|^118\.193\.115\.2$|"
    r"^45\.192\.97\.170$|^74\.91\.26\.218$|^69\.30\.245\.50$|"
    r"^104\.152\.209\.49$|^198\.204\.|^192\.151\.150\.154$|"
    r"^88\.212\.|^31\.148\.48\.15$|^23\.237\.104\.106$|^213\.91\.179\.28$|"
    r"^8\.138\.7\.223$|^183\.196\.25\.171$|^38\.75\.136\.137$|"
    r"^173\.208\.234\.146$|^112\.27\.5\.218$|^122\.136\.195\.178$|"
    r"^example\.com|^your-server)", re.I)
BAD_PATH = re.compile(r"/(?:rtp|udp|rtsp)/|/239\.", re.I)
# 明显境外/非大陆节点域名后缀
BAD_DOMAIN = re.compile(
    r"(?:akamaized\.net|cdn-redge\.media|telvue\.com|trace\.plus|"
    r"ektv\.in|metshop\.top|pishow\.tv|bozztv\.com|jmp2\.uk|"
    r"yang-1989\.xyz|wcetv\.com|eac-news\.com|kankanlive\.com|"
    r"jdshipin\.com|github\.io|264788\.xyz|7766\.org|0472\.org)", re.I)
AD_RX = re.compile(
    r"收费|付费|会员|加群|客服|扫码|二维码|推广|广告|福利|试看|秒杀|购买|下单|"
    r"关注公众号|公众号|下载APP|充值|解锁|激活码|加盟|代理", re.I)
AD_URL = re.compile(
    r"vip_notice|/notice|guanggao|/ads?/|/adv/|advert|pay\.|/buy|jiameng|"
    r"tuiguang|/gg/|qrcode|shikan|/trial", re.I)

FILM_KW = ("电影", "剧场", "影视", "电视剧", "影院", "CCTV-6")
SD_KW = ("山东", "齐鲁")

CONFIGS = [
    "tvbox.json", "tvbox-lite.json", "tvbox-network.json", "tvbox-home.json",
    "tvbox-full-homefirst.json", "tvbox-lite-homefirst.json",
    "tvbox-network-homefirst.json", "tvbox-quality.json", "tvbox-cn-fast.json",
    "tvbox-stable7.json",
]


def norm_name(name):
    """CCTV1 -> CCTV-1，与历史专列表命名一致。"""
    return re.sub(r"^(CCTV)(\d)", r"\1-\2", name.strip())


def load_source(path):
    if path:
        with open(path, encoding="utf-8") as f:
            return f.read()
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")


def line_ok(u, name):
    u = str(u or "").split("$")[0].strip()   # 剥离 $LR•IPV4•N『线路X』后缀
    if not u.startswith(("http://", "https://")):
        return False
    parts = u.split("/", 3)
    if len(parts) < 3:
        return False
    host = parts[2].split(":")[0]
    if BAD_HOST.search(host) or BAD_PATH.search(u) or BAD_DOMAIN.search(host):
        return False
    if AD_RX.search(name) or AD_URL.search(u):
        return False
    return True


def line_rank(u):
    host = u.split("/", 3)[2].split(":")[0]
    if host == EPG_HOST:
        return 0                                   # 移动 EPG 单播，首选
    if any(g in host for g in GOOD_CDN):
        return 1                                   # 已验证可播的国内 CDN
    return 2                                       # 其余国内线路作冗余


def parse(text):
    """解析 M3U -> {频道名: {"urls": [纯 URL], "groups": set()}}，按线路质量排序。"""
    nm = grp = ""
    by = {}
    for l in text.splitlines():
        l = l.strip()
        if l.startswith("#EXTINF"):
            g = re.search(r'group-title="([^"]*)"', l)
            n = re.search(r'tvg-name="([^"]*)"', l)
            grp = g.group(1) if g else ""
            nm = n.group(1) if n else l.rsplit(",", 1)[-1].strip()
            nm = norm_name(nm)
        elif l.startswith(("http://", "https://")):
            u = l.split("$")[0].strip()
            if not nm or not line_ok(u, nm):
                continue
            by.setdefault(nm, {"urls": [], "groups": set()})
            d = by[nm]
            if u not in d["urls"]:
                d["urls"].append(u)
            d["groups"].add(grp)
    for nm, d in by.items():
        d["urls"].sort(key=line_rank)
    return by


def classify(by, max_lines):
    groups = {"山东": [], "央视": [], "卫视": [], "影视剧场": []}
    for name, d in by.items():
        grps = d["groups"]
        if any(k in name for k in SD_KW):
            g = "山东"
        elif "央视" in grps or re.match(r"^CCTV-\d|^CGTN", name, re.I):
            g = "央视"
        elif "卫视" in grps or "卫视" in name:
            g = "卫视"
        elif any(k in name for k in FILM_KW) and "点播" not in " ".join(grps):
            g = "影视剧场"
        else:
            continue
        groups[g].append((name, d["urls"][:max_lines]))
    return groups


def render_txt(groups):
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


def render_sd_m3u(by, max_lines=6):
    """山东台专列表：山东频道多条线路，纯 M3U、无后缀污染。"""
    out = ["#EXTM3U"]
    picked = 0
    sd = [(n, d["urls"][:max_lines]) for n, d in by.items()
          if any(k in n for k in SD_KW)]
    for name, urls in sd:
        used = []
        for u in urls:
            if u in used:
                continue
            used.append(u)
            i = len(used)
            label = name if i == 1 else "%s·%d" % (name, i)
            out.append('#EXTINF:-1 tvg-name="%s" group-title="山东",%s' % (name, label))
            out.append(u)
            picked += 1
    return "\n".join(out) + "\n", picked


def inject_configs(sd_exists):
    e1 = {"name": IPTV_ENTRY, "type": "0", "url": IPTV_LIST_URL}
    common.client_compat(e1, "live")
    e2 = {"name": SD_ENTRY, "type": "0", "url": SD_LIST_URL}
    common.client_compat(e2, "live")
    changed = 0
    for cfg in CONFIGS:
        if not os.path.exists(cfg):
            continue
        d = common.load_json(cfg, {}) or {}
        lives = d.get("lives") or []
        # 移除旧河南专列表、所有历史域名的 iptv.txt / live-shandong.m3u，去重
        out = [g for g in lives
               if str(g.get("url") or "") not in OLD_LIST_URLS
               and not str(g.get("url") or "").endswith("/iptv.txt")
               and not str(g.get("url") or "").endswith("/live-shandong.m3u")
               and g.get("name") not in (IPTV_ENTRY, SD_ENTRY)]
        seen, dedup = set(), []
        for g in out:
            u = str(g.get("url") or "")
            if u in seen:
                continue
            seen.add(u)
            dedup.append(g)
        dedup = [e1] + ([e2] if sd_exists else []) + dedup
        d["lives"] = dedup
        if isinstance(d.get("_meta"), dict):
            d["_meta"]["lives"] = len(dedup)
        if common.write_json(cfg, d, skip_unchanged=True):
            changed += 1
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", help="本地 M3U；缺省从 SOURCE_URL 拉取")
    ap.add_argument("--out", default=IPTV_LIST)
    ap.add_argument("--max-lines", type=int, default=4)
    ap.add_argument("--apply", action="store_true", help="置顶注入全部配置")
    args = ap.parse_args()

    old = open(args.out, encoding="utf-8").read() if os.path.exists(args.out) else ""
    by = parse(load_source(args.source))
    groups = classify(by, args.max_lines)
    text = render_txt(groups)
    if not text.strip().startswith("山东,#genre#") or "://" not in text:
        raise SystemExit("筛选结果为空，保留上一版 iptv.txt，绝不覆盖")
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)

    sd_text, sd_lines = render_sd_m3u(by)
    with open(SD_LIST, "w", encoding="utf-8") as f:
        f.write(sd_text)

    if os.path.isdir("site"):
        with open(os.path.join("site", IPTV_LIST), "w", encoding="utf-8") as f:
            f.write(text)
        with open(os.path.join("site", SD_LIST), "w", encoding="utf-8") as f:
            f.write(sd_text)

    stat = {g: len(v) for g, v in groups.items()}
    info = {"out": args.out, "source": SOURCE_URL, "channels": stat,
            "total_channels": sum(stat.values()),
            "total_lines": sum(1 for l in text.splitlines()
                               if "," in l and l.split(",", 1)[1].startswith("http")),
            "shandong_list_lines": sd_lines}
    if args.apply:
        info["configs_updated"] = inject_configs(sd_lines > 0)
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    main()
