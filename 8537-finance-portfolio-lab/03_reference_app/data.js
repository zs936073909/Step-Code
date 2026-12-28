/* 由 tools/build_data_js.py 依据 02_inputs/data/ 生成，请勿手改。 */
window.FINANCE_DATA = {
 "params": {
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
   {
    "level": "R1",
    "name": "保守型",
    "min_score": 8,
    "max_score": 12
   },
   {
    "level": "R2",
    "name": "稳健型",
    "min_score": 13,
    "max_score": 17
   },
   {
    "level": "R3",
    "name": "平衡型",
    "min_score": 18,
    "max_score": 22
   },
   {
    "level": "R4",
    "name": "成长型",
    "min_score": 23,
    "max_score": 27
   },
   {
    "level": "R5",
    "name": "进取型",
    "min_score": 28,
    "max_score": 32
   }
  ],
  "fee_erode_years": [
   5,
   10,
   15,
   20
  ],
  "quiz_min_score": 8,
  "quiz_max_score": 32
 },
 "presets": [
  {
   "level": "R1",
   "name": "保守型",
   "equity_pct": 10,
   "bond_pct": 60,
   "cash_pct": 25,
   "commodity_pct": 5,
   "gross_return_pct": 3.2
  },
  {
   "level": "R2",
   "name": "稳健型",
   "equity_pct": 25,
   "bond_pct": 50,
   "cash_pct": 15,
   "commodity_pct": 10,
   "gross_return_pct": 4.6
  },
  {
   "level": "R3",
   "name": "平衡型",
   "equity_pct": 45,
   "bond_pct": 35,
   "cash_pct": 10,
   "commodity_pct": 10,
   "gross_return_pct": 6.0
  },
  {
   "level": "R4",
   "name": "成长型",
   "equity_pct": 65,
   "bond_pct": 20,
   "cash_pct": 5,
   "commodity_pct": 10,
   "gross_return_pct": 7.4
  },
  {
   "level": "R5",
   "name": "进取型",
   "equity_pct": 80,
   "bond_pct": 10,
   "cash_pct": 5,
   "commodity_pct": 5,
   "gross_return_pct": 8.8
  }
 ],
 "quiz": [
  {
   "id": "Q1",
   "title": "您计划投入这笔资金的主要期限是？",
   "options": [
    {
     "label": "1 年以内",
     "score": 1
    },
    {
     "label": "1–3 年",
     "score": 2
    },
    {
     "label": "3–5 年",
     "score": 3
    },
    {
     "label": "5 年以上",
     "score": 4
    }
   ]
  },
  {
   "id": "Q2",
   "title": "若持仓一个月内下跌 15%，您最可能的做法是？",
   "options": [
    {
     "label": "立即全部赎回",
     "score": 1
    },
    {
     "label": "赎回一半止损",
     "score": 2
    },
    {
     "label": "继续持有观望",
     "score": 3
    },
    {
     "label": "逢低分批加仓",
     "score": 4
    }
   ]
  },
  {
   "id": "Q3",
   "title": "这笔投资资金占您家庭可投资金融资产的比例约为？",
   "options": [
    {
     "label": "50% 以上",
     "score": 1
    },
    {
     "label": "30%–50%",
     "score": 2
    },
    {
     "label": "10%–30%",
     "score": 3
    },
    {
     "label": "10% 以下",
     "score": 4
    }
   ]
  },
  {
   "id": "Q4",
   "title": "您对未来 3 年收入稳定性的判断是？",
   "options": [
    {
     "label": "收入波动大或不固定",
     "score": 1
    },
    {
     "label": "基本稳定但增长有限",
     "score": 2
    },
    {
     "label": "较稳定且有小幅增长",
     "score": 3
    },
    {
     "label": "非常稳定且持续增长",
     "score": 4
    }
   ]
  },
  {
   "id": "Q5",
   "title": "您更偏好哪种收益/波动组合（虚构示例，非承诺）？",
   "options": [
    {
     "label": "年化约 2%–3%，几乎不波动",
     "score": 1
    },
    {
     "label": "年化约 4%，最大回撤约 3%",
     "score": 2
    },
    {
     "label": "年化约 6%，最大回撤约 10%",
     "score": 3
    },
    {
     "label": "年化约 9%，可承受约 20% 回撤",
     "score": 4
    }
   ]
  },
  {
   "id": "Q6",
   "title": "您是否有 6 个月以上的应急备用金（与投资资金分开）？",
   "options": [
    {
     "label": "完全没有",
     "score": 1
    },
    {
     "label": "不足 3 个月",
     "score": 2
    },
    {
     "label": "3–6 个月",
     "score": 3
    },
    {
     "label": "6 个月以上",
     "score": 4
    }
   ]
  },
  {
   "id": "Q7",
   "title": "您投资过哪些资产类别（多选折算经验等级）？",
   "options": [
    {
     "label": "仅活期/货币基金",
     "score": 1
    },
    {
     "label": "银行理财或纯债基金",
     "score": 2
    },
    {
     "label": "混合或指数基金",
     "score": 3
    },
    {
     "label": "股票、ETF 或商品",
     "score": 4
    }
   ]
  },
  {
   "id": "Q8",
   "title": "您多久查看一次投资账户并调仓？",
   "options": [
    {
     "label": "每天盯盘、频繁买卖",
     "score": 1
    },
    {
     "label": "每周查看并常调整",
     "score": 2
    },
    {
     "label": "每月查看、按需微调",
     "score": 3
    },
    {
     "label": "按季度/年度纪律再平衡",
     "score": 4
    }
   ]
  }
 ],
 "asset_classes": [
  {
   "asset_key": "equity",
   "asset_name": "权益类（股票/股票基金）",
   "benchmark_note": "模拟沪深宽基长期年化中枢 7.5%，年化波动 20.0%"
  },
  {
   "asset_key": "bond",
   "asset_name": "固定收益类（利率债/纯债基金）",
   "benchmark_note": "模拟中债总财富指数长期年化中枢 3.8%，年化波动 2.5%"
  },
  {
   "asset_key": "cash",
   "asset_name": "现金管理类（货币基金/存款）",
   "benchmark_note": "模拟 7 天年化中枢 1.8%，年化波动 0.2%"
  },
  {
   "asset_key": "commodity",
   "asset_name": "商品与另类（黄金 ETF 等）",
   "benchmark_note": "模拟黄金长期年化中枢 4.5%，年化波动 14.0%"
  }
 ],
 "fee_tiers": [
  {
   "tier_code": "LOW",
   "tier_name": "低费率指数组合",
   "annual_mgmt_fee_pct": "0.2",
   "description": "被动指数工具组合管理费假设 0.2%/年"
  },
  {
   "tier_code": "STD",
   "tier_name": "主动管理组合",
   "annual_mgmt_fee_pct": "1.5",
   "description": "主动管理组合管理费假设 1.5%/年"
  }
 ],
 "market_scenarios": [
  {
   "scenario_id": "S01",
   "risk_level": "R1",
   "equity_return_pct": "5.61",
   "bond_return_pct": "3.85",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.04",
   "portfolio_return_pct": "3.423"
  },
  {
   "scenario_id": "S01",
   "risk_level": "R2",
   "equity_return_pct": "5.61",
   "bond_return_pct": "3.85",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.04",
   "portfolio_return_pct": "3.8015"
  },
  {
   "scenario_id": "S01",
   "risk_level": "R3",
   "equity_return_pct": "5.61",
   "bond_return_pct": "3.85",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.04",
   "portfolio_return_pct": "4.256"
  },
  {
   "scenario_id": "S01",
   "risk_level": "R4",
   "equity_return_pct": "5.61",
   "bond_return_pct": "3.85",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.04",
   "portfolio_return_pct": "4.7105"
  },
  {
   "scenario_id": "S01",
   "risk_level": "R5",
   "equity_return_pct": "5.61",
   "bond_return_pct": "3.85",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.04",
   "portfolio_return_pct": "5.065"
  },
  {
   "scenario_id": "S02",
   "risk_level": "R1",
   "equity_return_pct": "6.39",
   "bond_return_pct": "3.75",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.94",
   "portfolio_return_pct": "3.686"
  },
  {
   "scenario_id": "S02",
   "risk_level": "R2",
   "equity_return_pct": "6.39",
   "bond_return_pct": "3.75",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.94",
   "portfolio_return_pct": "4.4365"
  },
  {
   "scenario_id": "S02",
   "risk_level": "R3",
   "equity_return_pct": "6.39",
   "bond_return_pct": "3.75",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.94",
   "portfolio_return_pct": "5.062"
  },
  {
   "scenario_id": "S02",
   "risk_level": "R4",
   "equity_return_pct": "6.39",
   "bond_return_pct": "3.75",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.94",
   "portfolio_return_pct": "5.6875"
  },
  {
   "scenario_id": "S02",
   "risk_level": "R5",
   "equity_return_pct": "6.39",
   "bond_return_pct": "3.75",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.94",
   "portfolio_return_pct": "5.924"
  },
  {
   "scenario_id": "S03",
   "risk_level": "R1",
   "equity_return_pct": "2.95",
   "bond_return_pct": "4.49",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.84",
   "portfolio_return_pct": "3.581"
  },
  {
   "scenario_id": "S03",
   "risk_level": "R2",
   "equity_return_pct": "2.95",
   "bond_return_pct": "4.49",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.84",
   "portfolio_return_pct": "3.5365"
  },
  {
   "scenario_id": "S03",
   "risk_level": "R3",
   "equity_return_pct": "2.95",
   "bond_return_pct": "4.49",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.84",
   "portfolio_return_pct": "3.363"
  },
  {
   "scenario_id": "S03",
   "risk_level": "R4",
   "equity_return_pct": "2.95",
   "bond_return_pct": "4.49",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.84",
   "portfolio_return_pct": "3.1895"
  },
  {
   "scenario_id": "S03",
   "risk_level": "R5",
   "equity_return_pct": "2.95",
   "bond_return_pct": "4.49",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.84",
   "portfolio_return_pct": "3.041"
  },
  {
   "scenario_id": "S04",
   "risk_level": "R1",
   "equity_return_pct": "5.74",
   "bond_return_pct": "2.44",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.26",
   "portfolio_return_pct": "2.751"
  },
  {
   "scenario_id": "S04",
   "risk_level": "R2",
   "equity_return_pct": "5.74",
   "bond_return_pct": "2.44",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.26",
   "portfolio_return_pct": "3.451"
  },
  {
   "scenario_id": "S04",
   "risk_level": "R3",
   "equity_return_pct": "5.74",
   "bond_return_pct": "2.44",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.26",
   "portfolio_return_pct": "4.143"
  },
  {
   "scenario_id": "S04",
   "risk_level": "R4",
   "equity_return_pct": "5.74",
   "bond_return_pct": "2.44",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.26",
   "portfolio_return_pct": "4.835"
  },
  {
   "scenario_id": "S04",
   "risk_level": "R5",
   "equity_return_pct": "5.74",
   "bond_return_pct": "2.44",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.26",
   "portfolio_return_pct": "5.189"
  },
  {
   "scenario_id": "S05",
   "risk_level": "R1",
   "equity_return_pct": "4.17",
   "bond_return_pct": "4.71",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.94",
   "portfolio_return_pct": "3.84"
  },
  {
   "scenario_id": "S05",
   "risk_level": "R2",
   "equity_return_pct": "4.17",
   "bond_return_pct": "4.71",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.94",
   "portfolio_return_pct": "3.9615"
  },
  {
   "scenario_id": "S05",
   "risk_level": "R3",
   "equity_return_pct": "4.17",
   "bond_return_pct": "4.71",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.94",
   "portfolio_return_pct": "3.999"
  },
  {
   "scenario_id": "S05",
   "risk_level": "R4",
   "equity_return_pct": "4.17",
   "bond_return_pct": "4.71",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.94",
   "portfolio_return_pct": "4.0365"
  },
  {
   "scenario_id": "S05",
   "risk_level": "R5",
   "equity_return_pct": "4.17",
   "bond_return_pct": "4.71",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.94",
   "portfolio_return_pct": "4.044"
  },
  {
   "scenario_id": "S06",
   "risk_level": "R1",
   "equity_return_pct": "2.78",
   "bond_return_pct": "2.39",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.05",
   "portfolio_return_pct": "2.4145"
  },
  {
   "scenario_id": "S06",
   "risk_level": "R2",
   "equity_return_pct": "2.78",
   "bond_return_pct": "2.39",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.05",
   "portfolio_return_pct": "2.665"
  },
  {
   "scenario_id": "S06",
   "risk_level": "R3",
   "equity_return_pct": "2.78",
   "bond_return_pct": "2.39",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.05",
   "portfolio_return_pct": "2.7725"
  },
  {
   "scenario_id": "S06",
   "risk_level": "R4",
   "equity_return_pct": "2.78",
   "bond_return_pct": "2.39",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.05",
   "portfolio_return_pct": "2.88"
  },
  {
   "scenario_id": "S06",
   "risk_level": "R5",
   "equity_return_pct": "2.78",
   "bond_return_pct": "2.39",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.05",
   "portfolio_return_pct": "2.8055"
  },
  {
   "scenario_id": "S07",
   "risk_level": "R1",
   "equity_return_pct": "3.88",
   "bond_return_pct": "3.31",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "4.13",
   "portfolio_return_pct": "3.0305"
  },
  {
   "scenario_id": "S07",
   "risk_level": "R2",
   "equity_return_pct": "3.88",
   "bond_return_pct": "3.31",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "4.13",
   "portfolio_return_pct": "3.308"
  },
  {
   "scenario_id": "S07",
   "risk_level": "R3",
   "equity_return_pct": "3.88",
   "bond_return_pct": "3.31",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "4.13",
   "portfolio_return_pct": "3.4975"
  },
  {
   "scenario_id": "S07",
   "risk_level": "R4",
   "equity_return_pct": "3.88",
   "bond_return_pct": "3.31",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "4.13",
   "portfolio_return_pct": "3.687"
  },
  {
   "scenario_id": "S07",
   "risk_level": "R5",
   "equity_return_pct": "3.88",
   "bond_return_pct": "3.31",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "4.13",
   "portfolio_return_pct": "3.7315"
  },
  {
   "scenario_id": "S08",
   "risk_level": "R1",
   "equity_return_pct": "8.99",
   "bond_return_pct": "4.23",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "1.97",
   "portfolio_return_pct": "3.9855"
  },
  {
   "scenario_id": "S08",
   "risk_level": "R2",
   "equity_return_pct": "8.99",
   "bond_return_pct": "4.23",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "1.97",
   "portfolio_return_pct": "4.8295"
  },
  {
   "scenario_id": "S08",
   "risk_level": "R3",
   "equity_return_pct": "8.99",
   "bond_return_pct": "4.23",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "1.97",
   "portfolio_return_pct": "5.903"
  },
  {
   "scenario_id": "S08",
   "risk_level": "R4",
   "equity_return_pct": "8.99",
   "bond_return_pct": "4.23",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "1.97",
   "portfolio_return_pct": "6.9765"
  },
  {
   "scenario_id": "S08",
   "risk_level": "R5",
   "equity_return_pct": "8.99",
   "bond_return_pct": "4.23",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "1.97",
   "portfolio_return_pct": "7.8035"
  },
  {
   "scenario_id": "S09",
   "risk_level": "R1",
   "equity_return_pct": "1.88",
   "bond_return_pct": "2.69",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.37",
   "portfolio_return_pct": "2.3705"
  },
  {
   "scenario_id": "S09",
   "risk_level": "R2",
   "equity_return_pct": "1.88",
   "bond_return_pct": "2.69",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.37",
   "portfolio_return_pct": "2.322"
  },
  {
   "scenario_id": "S09",
   "risk_level": "R3",
   "equity_return_pct": "1.88",
   "bond_return_pct": "2.69",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.37",
   "portfolio_return_pct": "2.2045"
  },
  {
   "scenario_id": "S09",
   "risk_level": "R4",
   "equity_return_pct": "1.88",
   "bond_return_pct": "2.69",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.37",
   "portfolio_return_pct": "2.087"
  },
  {
   "scenario_id": "S09",
   "risk_level": "R5",
   "equity_return_pct": "1.88",
   "bond_return_pct": "2.69",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "2.37",
   "portfolio_return_pct": "1.9815"
  },
  {
   "scenario_id": "S10",
   "risk_level": "R1",
   "equity_return_pct": "2.44",
   "bond_return_pct": "3.98",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "3.14",
   "portfolio_return_pct": "3.239"
  },
  {
   "scenario_id": "S10",
   "risk_level": "R2",
   "equity_return_pct": "2.44",
   "bond_return_pct": "3.98",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "3.14",
   "portfolio_return_pct": "3.184"
  },
  {
   "scenario_id": "S10",
   "risk_level": "R3",
   "equity_return_pct": "2.44",
   "bond_return_pct": "3.98",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "3.14",
   "portfolio_return_pct": "2.985"
  },
  {
   "scenario_id": "S10",
   "risk_level": "R4",
   "equity_return_pct": "2.44",
   "bond_return_pct": "3.98",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "3.14",
   "portfolio_return_pct": "2.786"
  },
  {
   "scenario_id": "S10",
   "risk_level": "R5",
   "equity_return_pct": "2.44",
   "bond_return_pct": "3.98",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "3.14",
   "portfolio_return_pct": "2.597"
  },
  {
   "scenario_id": "S11",
   "risk_level": "R1",
   "equity_return_pct": "1.93",
   "bond_return_pct": "4.64",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.53",
   "portfolio_return_pct": "3.7035"
  },
  {
   "scenario_id": "S11",
   "risk_level": "R2",
   "equity_return_pct": "1.93",
   "bond_return_pct": "4.64",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.53",
   "portfolio_return_pct": "3.6255"
  },
  {
   "scenario_id": "S11",
   "risk_level": "R3",
   "equity_return_pct": "1.93",
   "bond_return_pct": "4.64",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.53",
   "portfolio_return_pct": "3.2255"
  },
  {
   "scenario_id": "S11",
   "risk_level": "R4",
   "equity_return_pct": "1.93",
   "bond_return_pct": "4.64",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.53",
   "portfolio_return_pct": "2.8255"
  },
  {
   "scenario_id": "S11",
   "risk_level": "R5",
   "equity_return_pct": "1.93",
   "bond_return_pct": "4.64",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "5.53",
   "portfolio_return_pct": "2.3745"
  },
  {
   "scenario_id": "S12",
   "risk_level": "R1",
   "equity_return_pct": "3.07",
   "bond_return_pct": "5.03",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.3",
   "portfolio_return_pct": "4.09"
  },
  {
   "scenario_id": "S12",
   "risk_level": "R2",
   "equity_return_pct": "3.07",
   "bond_return_pct": "5.03",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.3",
   "portfolio_return_pct": "4.1825"
  },
  {
   "scenario_id": "S12",
   "risk_level": "R3",
   "equity_return_pct": "3.07",
   "bond_return_pct": "5.03",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.3",
   "portfolio_return_pct": "3.952"
  },
  {
   "scenario_id": "S12",
   "risk_level": "R4",
   "equity_return_pct": "3.07",
   "bond_return_pct": "5.03",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.3",
   "portfolio_return_pct": "3.7215"
  },
  {
   "scenario_id": "S12",
   "risk_level": "R5",
   "equity_return_pct": "3.07",
   "bond_return_pct": "5.03",
   "cash_return_pct": "1.8",
   "commodity_return_pct": "6.3",
   "portfolio_return_pct": "3.364"
  }
 ]
};
