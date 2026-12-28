#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成「一杯咖啡的旅程」信息图所需的全部合成数据（固定种子、可复现）。

用法:
    python3 tools/gen_data.py                    # 默认 seed=20261227，写 02_inputs/data/
    python3 tools/gen_data.py --seed 20261227 --out 02_inputs/data
仅用 Python 标准库；不含任何真实企业/个人数据。
"""
import argparse, csv, json, os, random, sys

SEED_DEFAULT = 20261227

# 5 个虚构产区：面积(亩) 合计 125000 = 12.5 万亩；产量(吨) 合计 18000 = 1.8 万吨
REGIONS = [
    # region_id, name, area_mu, yield_ton, altitude_m, harvest_start, harvest_end
    ("R01", "普洱·思茅", 32000, 4600, 1350, "2025-11-05", "2026-02-20"),
    ("R02", "保山·潞江坝", 28000, 4100, 1100, "2025-11-12", "2026-02-28"),
    ("R03", "临沧·双江", 25000, 3600, 1500, "2025-11-20", "2026-03-05"),
    ("R04", "德宏·芒市", 22000, 3100, 1250, "2025-11-08", "2026-02-25"),
    ("R05", "西双版纳·勐海", 18000, 2600, 1650, "2025-11-01", "2026-02-15"),
]
MONTHS = ["11月", "12月", "次年1月"]

# 5 个产业链环节：天数合计 45 天
STAGES = [
    (1, "采摘", 2, "人工手摘全红果"),
    (2, "初加工", 16, "日晒 / 水洗处理"),
    (3, "仓储静置", 14, "恒湿麻袋仓静置养豆"),
    (4, "干线运输", 9, "冷链干线段运至烘焙中心"),
    (5, "烘焙", 4, "小批量曲线烘焙与冷却"),
]

# 5 个销售渠道：占比合计 100.0%；均价为虚构挂牌均价（元/杯）
CHANNELS = [
    ("C1", "到店自提", 32, 18),
    ("C2", "外卖配送", 28, 24),
    ("C3", "办公团购", 18, 20),
    ("C4", "商超货架", 14, 16),
    ("C5", "酒店餐饮", 8, 32),
]

PARAMS = {
    "seed": SEED_DEFAULT,
    "brand": "山麓咖啡",
    "theme": "一杯咖啡的旅程：从云南产区到城市门店",
    "roast_loss_pct": 16,
    "dose_g": 18,
    "days_per_year": 365,
    "months": MONTHS,
}


def w_csv(path, header, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=SEED_DEFAULT)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = a.out or os.path.join(root, "02_inputs", "data")
    os.makedirs(out, exist_ok=True)

    params = dict(PARAMS)
    params["seed"] = a.seed
    with open(os.path.join(out, "params.json"), "w", encoding="utf-8") as f:
        json.dump(params, f, ensure_ascii=False, indent=2)
        f.write("\n")

    w_csv(os.path.join(out, "regions.csv"),
          ["region_id", "name", "area_mu", "yield_ton", "altitude_m", "harvest_start", "harvest_end"],
          REGIONS)

    # 月度产量：用种子随机把每个产区的年产量拆到 3 个月份，第三个月取残差保证合计严格相等
    rng = random.Random(a.seed)
    mrows = []
    for rid, _name, _area, yton, *_ in REGIONS:
        m1 = round(yton * rng.uniform(0.30, 0.40), 1)
        m2 = round(yton * rng.uniform(0.32, 0.40), 1)
        m3 = round(yton - m1 - m2, 1)
        for m, v in zip(MONTHS, (m1, m2, m3)):
            mrows.append([rid, m, f"{v:.1f}"])
    w_csv(os.path.join(out, "monthly_output.csv"), ["region_id", "month", "yield_ton"], mrows)

    w_csv(os.path.join(out, "stages.csv"), ["seq", "stage", "days", "operation"], STAGES)
    w_csv(os.path.join(out, "channels.csv"),
          ["channel_id", "name", "share_pct", "avg_price_yuan"],
          CHANNELS)

    # 自检：合计必须等于题面口径
    assert sum(r[2] for r in REGIONS) == 125000
    assert sum(r[3] for r in REGIONS) == 18000
    assert sum(float(r[2]) for r in mrows) == 18000.0
    assert sum(s[2] for s in STAGES) == 45
    assert sum(c[2] for c in CHANNELS) == 100
    print(f"DATA OK: seed={a.seed} -> {out}")
    print("  regions=5 area_mu=125000 yield_ton=18000 stages=5 days=45 channels=5 share_sum=100")


if __name__ == "__main__":
    sys.exit(main())
