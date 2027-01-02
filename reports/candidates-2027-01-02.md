# 上游候选发现报告 · 2027-01-02

- 挖到 URL：79，评估：69，有边际贡献：8，拉取失败：61
- 基线：当前线上 `tvbox.json` 去重后 1547 个站点键
- 判定环境：github-actions（耗时 20s）

「新站点」= 相对线上配置去重后能新增的节点数，不是该源自身的站点总数。

| 新站点 | 其中采集型 | 直播 | 解析 | 源内站点 | URL | 来源 |
|---:|---:|---:|---:|---:|---|---|
| 137 | 37 | 5 | 8 | 153 | `https://qist.wyfc.qzz.io/jsm.json` | qist/tvbox |
| 51 | 12 | 1 | 24 | 64 | `https://gitlab.com/noimank/tvbox/-/raw/main/tvbox1.json` | noimank多仓, 多仓聚合 |
| 45 | 0 | 4 | 35 | 46 | `https://android.lushunming.qzz.io/json/index.json` | youhunwl/TVAPP |
| 28 | 1 | 0 | 4 | 37 | `https://tv.xn--yhqu5zs87a.top/` | laoma528/awesome-zhuiju-free |
| 27 | 18 | 0 | 20 | 27 | `https://www.yingm.cc/dm/dm.json` | youhunwl/TVAPP |
| 11 | 0 | 2 | 4 | 99 | `https://9280.kstore.vip/newwex.json` | youhunwl/TVAPP |
| 8 | 0 | 7 | 2 | 88 | `https://9763.kstore.vip/aowu.json` | youhunwl/TVAPP |
| 3 | 0 | 0 | 2 | 3 | `https://xkykmovie.com/api/tvbox/config` | youhunwl/TVAPP |

## 一键并入

```bash
python scripts/merge_candidates.py --take 5
```

会按顺序把前 N 个 URL 追加到 `sources.txt`（自动跳过已收录项），提交后次日构建生效。
