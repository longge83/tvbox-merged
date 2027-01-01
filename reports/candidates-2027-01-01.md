# 上游候选发现报告 · 2027-01-01

- 挖到 URL：146，评估：80，有边际贡献：17，拉取失败：63
- 基线：当前线上 `tvbox.json` 去重后 1551 个站点键
- 判定环境：github-actions（耗时 16s）

「新站点」= 相对线上配置去重后能新增的节点数，不是该源自身的站点总数。

| 新站点 | 其中采集型 | 直播 | 解析 | 源内站点 | URL | 来源 |
|---:|---:|---:|---:|---:|---|---|
| 254 | 26 | 21 | 82 | 624 | `https://raw.githubusercontent.com/Lightconer/tvbox-ysc-config/main/output/单仓聚合.json` | Lightconer/tvbox-ysc-config |
| 227 | 131 | 1 | 6 | 233 | `https://raw.githubusercontent.com/davidlee6628/ssr/main/ts888.json` | davidlee6628/ssr |
| 161 | 161 | 0 | 30 | 178 | `https://raw.githubusercontent.com/HowKongFish/tvbox-json/main/merged.json` | HowKongFish/tvbox-json |
| 140 | 37 | 5 | 8 | 158 | `https://qist.wyfc.qzz.io/jsm.json` | qist/tvbox |
| 98 | 0 | 1 | 0 | 100 | `https://raw.githubusercontent.com/apaodh/apaodh/main/backups/my.json` | apaodh/apaodh |
| 88 | 15 | 12 | 9 | 93 | `https://raw.githubusercontent.com/chitue/dongliTV/main/api.json` | chitue/dongliTV |
| 75 | 32 | 17 | 103 | 75 | `https://raw.githubusercontent.com/davidlee6628/ssr/main/ct.json` | davidlee6628/ssr |
| 51 | 12 | 1 | 24 | 64 | `https://gitlab.com/noimank/tvbox/-/raw/main/tvbox1.json` | noimank多仓, 多仓聚合 |
| 48 | 9 | 2 | 17 | 53 | `https://raw.githubusercontent.com/Lightconer/tvbox-ysc-config/main/output/4k.json` | Lightconer/tvbox-ysc-config |
| 45 | 0 | 4 | 35 | 46 | `https://android.lushunming.qzz.io/json/index.json` | youhunwl/TVAPP |
| 32 | 26 | 7 | 103 | 32 | `https://raw.githubusercontent.com/davidlee6628/ssr/main/BT.json` | davidlee6628/ssr |
| 27 | 3 | 1 | 0 | 29 | `https://raw.githubusercontent.com/fengzhiku123/ysc-api/main/fongmi.json` | fengzhiku123/ysc-api |
| 11 | 0 | 2 | 4 | 99 | `https://9280.kstore.vip/newwex.json` | youhunwl/TVAPP |
| 11 | 3 | 1 | 4 | 34 | `https://raw.githubusercontent.com/fengzhiku123/ysc-api/main/tvbox.json` | fengzhiku123/ysc-api |
| 10 | 1 | 2 | 11 | 12 | `https://raw.githubusercontent.com/Lightconer/tvbox-ysc-config/main/output/ouge.json` | Lightconer/tvbox-ysc-config |
| 8 | 0 | 7 | 2 | 88 | `https://9763.kstore.vip/aowu.json` | youhunwl/TVAPP |
| 6 | 1 | 1 | 4 | 43 | `https://raw.githubusercontent.com/Lightconer/tvbox-ysc-config/main/output/feimao.json` | Lightconer/tvbox-ysc-config |

## 一键并入

```bash
python scripts/merge_candidates.py --take 5
```

会按顺序把前 N 个 URL 追加到 `sources.txt`（自动跳过已收录项），提交后次日构建生效。
