#!/usr/bin/env python3
"""从用户自建可播服务生成山东联通/东营专列表 iptv.txt 与 live-shandong.m3u，
并置顶注入全部 TVBox 配置。

线路库：用户自建 Docker 服务 http://dycxy.top:1905/ 每日实时返回的 M3U。
  该服务在山东东营本地实测可播，线路多为同源代理短链（/频道ID、/iqilu-*、
  /proxy/*），天然绕开外省广电 CDN 与跨网阻断问题。
  因此不再按域名黑名单筛选，只做格式清洗与分组归类，忠实保留全部可播频道。
频道：山东（置顶）+ 央视 + 卫视 + 影视（含 CCTV6/8、CHC、地方影视等）。

用法：
  python scripts/build_iptv.py                 # 拉取上游，生成 iptv.txt + live-shandong.m3u
  python scripts/build_iptv.py --apply         # 同时置顶注入 10 份配置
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

SOURCE_URL = os.getenv("IPTV_SOURCE_URL", "http://dycxy.top:1905/")
PAGES_BASE = os.getenv("IPTV_PAGES_BASE", "https://dimogu.github.io/tvbox-merged/")
IPTV_LIST = "iptv.txt"
IPTV_LIST_URL = PAGES_BASE + IPTV_LIST
SD_LIST = "live-shandong.m3u"
SD_LIST_URL = PAGES_BASE + SD_LIST
IPTV_ENTRY = "山东联通 · 央视卫视影视"
SD_ENTRY = "山东台 · 自建校验"
OLD_LIST_URLS = (PAGES_BASE + "live-henan.m3u", PAGES_BASE + "live-shandong.m3u")

# 输出分组与顺序（山东置顶）
GROUPS = ("山东", "央视", "卫视", "影视")
AD_RX = re.compile(
    r"收费|付费|会员|加群|客服|扫码|二维码|推广|广告|福利|试看|秒杀|购买|下单|"
    r"关注公众号|公众号|下载APP|充值|解锁|激活码|加盟|代理", re.I)

CONFIGS = [
    "tvbox.json", "tvbox-lite.json", "tvbox-network.json", "tvbox-home.json",
    "tvbox-full-homefirst.json", "tvbox-lite-homefirst.json",
    "tvbox-network-homefirst.json", "tvbox-quality.json", "tvbox-cn-fast.json",
    "tvbox-stable7.json",
]


def norm_name(name):
    """CCTV1综合 -> CCTV-1综合，与历史专列表命名一致。"""
    return re.sub(r"^(CCTV)(\d)", r"\1-\2", name.strip())


def load_source(path):
    if path:
        with open(path, encoding="utf-8") as f:
            return f.read()
    req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "ignore")


def parse(text):
    """解析上游 M3U -> {group: [(name, url, logo, catchup_attrs)]}。

    忠实保留自建服务给出的全部频道与线路，只剥离 $LR 备注后缀、去空行、
    过滤明显收费/广告频道名。
    """
    out = {g: [] for g in GROUPS}
    seen = {g: set() for g in GROUPS}
    nm = grp = logo = attrs = ""
    for raw in text.splitlines():
        l = raw.strip()
        if l.startswith("#EXTINF"):
            g = re.search(r'group-title="([^"]*)"', l)
            o = re.search(r'tvg-logo="([^"]*)"', l)
            n = re.search(r'tvg-name="([^"]*)"', l)
            grp = g.group(1).strip() if g else ""
            logo = o.group(1).strip() if o else ""
            nm = n.group(1).strip() if n else l.rsplit(",", 1)[-1].strip()
            nm = norm_name(nm)
            # 保留 catchup / catchup-source 属性供影视仓回看
            ca = re.search(r'catchup="([^"]*)"', l)
            cs = re.search(r'catchup-source="([^"]*)"', l)
            attrs = ""
            if ca:
                attrs += ' catchup="%s"' % ca.group(1)
            if cs:
                attrs += ' catchup-source="%s"' % cs.group(1)
        elif l.startswith(("http://", "https://")):
            u = l.split("$")[0].strip()
            if not nm or not u or AD_RX.search(nm):
                continue
            # 按上游分组归类；央视/卫视/山东/影视之外的（如"未分组"）跳过
            g = grp if grp in GROUPS else None
            if not g:
                if re.match(r"^CCTV-\d|^CGTN", nm, re.I):
                    g = "央视"
                elif "卫视" in nm:
                    g = "卫视"
                elif any(k in nm for k in ("山东", "齐鲁", "青岛", "东营")):
                    g = "山东"
                elif any(k in nm for k in ("电影", "剧场", "影视", "电视剧", "影院")):
                    g = "影视"
            if not g or u in seen[g]:
                continue
            seen[g].add(u)
            out[g].append((nm, u, logo, attrs))
    return out


def render_txt(groups):
    out = []
    for g in GROUPS:
        if not groups[g]:
            continue
        out.append(f"{g},#genre#")
        for name, u, _, _ in groups[g]:
            out.append(f"{name},{u}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def render_sd_m3u(groups):
    """山东台专列表：保留上游 M3U 的 logo 与回看属性，纯标准 M3U。"""
    out = ["#EXTM3U"]
    for name, u, logo, attrs in groups.get("山东", []):
        logo_attr = ' tvg-logo="%s"' % logo if logo else ""
        out.append('#EXTINF:-1 tvg-name="%s"%s%s group-title="山东",%s' %
                   (name, logo_attr, attrs, name))
        out.append(u)
    return "\n".join(out) + "\n", len(groups.get("山东", []))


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
    ap.add_argument("--apply", action="store_true", help="置顶注入全部配置")
    args = ap.parse_args()

    groups = parse(load_source(args.source))
    text = render_txt(groups)
    if not text.strip().startswith("山东,#genre#") or "://" not in text:
        raise SystemExit("筛选结果为空，保留上一版 iptv.txt，绝不覆盖")
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(text)

    sd_text, sd_lines = render_sd_m3u(groups)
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
