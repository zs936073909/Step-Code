#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""固定种子合成 02_inputs/data/ 数据（原创合成，无真实个人隐私或企业生产数据）。
用法：python3 tools/gen_data.py （重复运行字节一致）
"""
import csv, json, os, random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "02_inputs", "data")
SEED = 20261228

PRESETS = [
    {"level": "R1", "name": "保守型", "equity_pct": 10, "bond_pct": 60, "cash_pct": 25, "commodity_pct": 5, "gross_return_pct": 3.2},
    {"level": "R2", "name": "稳健型", "equity_pct": 25, "bond_pct": 50, "cash_pct": 15, "commodity_pct": 10, "gross_return_pct": 4.6},
    {"level": "R3", "name": "平衡型", "equity_pct": 45, "bond_pct": 35, "cash_pct": 10, "commodity_pct": 10, "gross_return_pct": 6.0},
    {"level": "R4", "name": "成长型", "equity_pct": 65, "bond_pct": 20, "cash_pct": 5, "commodity_pct": 10, "gross_return_pct": 7.4},
    {"level": "R5", "name": "进取型", "equity_pct": 80, "bond_pct": 10, "cash_pct": 5, "commodity_pct": 5, "gross_return_pct": 8.8},
]

PARAMS = {
    "brand": "恒远财富实验室",
    "currency": "CNY",
    "principal_default": 100000,
    "principal_min": 1000,
    "principal_max": 10000000,
    "years_default": 10,
    "years_min": 1,
    "years_max": 20,
    "monthly_contrib_default": 2000,
    "monthly_contrib_max": 50000,
    "inflation_default_pct": 2.0,
    "inflation_min_pct": 0.0,
    "inflation_max_pct": 5.0,
    "fee_low_pct": 0.2,
    "fee_high_pct": 1.5,
    "fee_default_pct": 1.5,
    "risk_bands": [
        {"level": "R1", "name": "保守型", "min_score": 8, "max_score": 12},
        {"level": "R2", "name": "稳健型", "min_score": 13, "max_score": 17},
        {"level": "R3", "name": "平衡型", "min_score": 18, "max_score": 22},
        {"level": "R4", "name": "成长型", "min_score": 23, "max_score": 27},
        {"level": "R5", "name": "进取型", "min_score": 28, "max_score": 32}
    ],
    "fee_erode_years": [5, 10, 15, 20],
    "quiz_min_score": 8,
    "quiz_max_score": 32,
}

QUESTIONS = [
    {"id": "Q1", "title": "您计划投入这笔资金的主要期限是？", "options": ["1 年以内", "1–3 年", "3–5 年", "5 年以上"]},
    {"id": "Q2", "title": "若持仓一个月内下跌 15%，您最可能的做法是？", "options": ["立即全部赎回", "赎回一半止损", "继续持有观望", "逢低分批加仓"]},
    {"id": "Q3", "title": "这笔投资资金占您家庭可投资金融资产的比例约为？", "options": ["50% 以上", "30%–50%", "10%–30%", "10% 以下"]},
    {"id": "Q4", "title": "您对未来 3 年收入稳定性的判断是？", "options": ["收入波动大或不固定", "基本稳定但增长有限", "较稳定且有小幅增长", "非常稳定且持续增长"]},
    {"id": "Q5", "title": "您更偏好哪种收益/波动组合（虚构示例，非承诺）？", "options": ["年化约 2%–3%，几乎不波动", "年化约 4%，最大回撤约 3%", "年化约 6%，最大回撤约 10%", "年化约 9%，可承受约 20% 回撤"]},
    {"id": "Q6", "title": "您是否有 6 个月以上的应急备用金（与投资资金分开）？", "options": ["完全没有", "不足 3 个月", "3–6 个月", "6 个月以上"]},
    {"id": "Q7", "title": "您投资过哪些资产类别（多选折算经验等级）？", "options": ["仅活期/货币基金", "银行理财或纯债基金", "混合或指数基金", "股票、ETF 或商品"]},
    {"id": "Q8", "title": "您多久查看一次投资账户并调仓？", "options": ["每天盯盘、频繁买卖", "每周查看并常调整", "每月查看、按需微调", "按季度/年度纪律再平衡"]},
]

ASSET_CLASSES = [
    ("equity", "权益类（股票/股票基金）", "模拟沪深宽基长期年化中枢 7.5%，年化波动 20.0%"),
    ("bond", "固定收益类（利率债/纯债基金）", "模拟中债总财富指数长期年化中枢 3.8%，年化波动 2.5%"),
    ("cash", "现金管理类（货币基金/存款）", "模拟 7 天年化中枢 1.8%，年化波动 0.2%"),
    ("commodity", "商品与另类（黄金 ETF 等）", "模拟黄金长期年化中枢 4.5%，年化波动 14.0%"),
]

def main():
    os.makedirs(OUT, exist_ok=True)
    rng = random.Random(SEED)
    with open(os.path.join(OUT, "params.json"), "w", encoding="utf-8") as f:
        json.dump(PARAMS, f, ensure_ascii=False, indent=2)
        f.write("\n")
    with open(os.path.join(OUT, "allocation_presets.json"), "w", encoding="utf-8") as f:
        json.dump(PRESETS, f, ensure_ascii=False, indent=2)
        f.write("\n")
    quiz = [{"id": q["id"], "title": q["title"], "options": [{"label": lbl, "score": i + 1} for i, lbl in enumerate(q["options"])]} for q in QUESTIONS]
    with open(os.path.join(OUT, "quiz.json"), "w", encoding="utf-8") as f:
        json.dump(quiz, f, ensure_ascii=False, indent=2)
        f.write("\n")
    # 12 个合成情景：给定固定随机种子的宏观偏离（确定性、非市场预测）
    scen_rows = []
    for k in range(12):
        sid = f"S{k+1:02d}"
        shock_eq = round(rng.uniform(-6.0, 4.0), 2)
        shock_bd = round(rng.uniform(-1.5, 1.5), 2)
        shock_cm = round(rng.uniform(-3.0, 3.0), 2)
        for level in PRESETS:
            w_eq, w_bd, w_cs, w_cm = [level[x] / 100.0 for x in ("equity_pct", "bond_pct", "cash_pct", "commodity_pct")]
            # 基准情景加权收益 + 偏离项（现金不受冲击）
            base = w_eq * 7.5 + w_bd * 3.8 + w_cs * 1.8 + w_cm * 4.5
            pert = w_eq * shock_eq + w_bd * shock_bd + w_cm * shock_cm
            scen_rows.append({
                "scenario_id": sid,
                "risk_level": level["level"],
                "equity_return_pct": round(7.5 + shock_eq, 2),
                "bond_return_pct": round(3.8 + shock_bd, 2),
                "cash_return_pct": 1.8,
                "commodity_return_pct": round(4.5 + shock_cm, 2),
                "portfolio_return_pct": round(base + pert, 4),
            })
    with open(os.path.join(OUT, "market_scenarios.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(scen_rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(scen_rows)
    # 资产类别说明表
    with open(os.path.join(OUT, "asset_classes.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["asset_key", "asset_name", "benchmark_note"])
        for r in ASSET_CLASSES:
            w.writerow(list(r))
    # 费率档位表（合成示例）
    with open(os.path.join(OUT, "fee_tiers.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["tier_code", "tier_name", "annual_mgmt_fee_pct", "description"])
        w.writerow(["LOW", "低费率指数组合", "0.2", "被动指数工具组合管理费假设 0.2%/年"])
        w.writerow(["STD", "主动管理组合", "1.5", "主动管理组合管理费假设 1.5%/年"])
    print("generated data files in", OUT, "seed=", SEED)

if __name__ == "__main__":
    main()
