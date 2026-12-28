/* 由 tools/build_data_js.py 从 02_inputs/data/ 生成，请勿手改（改数据请改 CSV 后重跑）。 */
window.INFOGRAPHIC_DATA = {
 "params": {
  "seed": 20261227,
  "brand": "山麓咖啡",
  "theme": "一杯咖啡的旅程：从云南产区到城市门店",
  "roast_loss_pct": 16,
  "dose_g": 18,
  "days_per_year": 365,
  "months": [
   "11月",
   "12月",
   "次年1月"
  ]
 },
 "regions": [
  {
   "region_id": "R01",
   "name": "普洱·思茅",
   "area_mu": 32000,
   "yield_ton": 4600,
   "altitude_m": 1350,
   "harvest_start": "2025-11-05",
   "harvest_end": "2026-02-20"
  },
  {
   "region_id": "R02",
   "name": "保山·潞江坝",
   "area_mu": 28000,
   "yield_ton": 4100,
   "altitude_m": 1100,
   "harvest_start": "2025-11-12",
   "harvest_end": "2026-02-28"
  },
  {
   "region_id": "R03",
   "name": "临沧·双江",
   "area_mu": 25000,
   "yield_ton": 3600,
   "altitude_m": 1500,
   "harvest_start": "2025-11-20",
   "harvest_end": "2026-03-05"
  },
  {
   "region_id": "R04",
   "name": "德宏·芒市",
   "area_mu": 22000,
   "yield_ton": 3100,
   "altitude_m": 1250,
   "harvest_start": "2025-11-08",
   "harvest_end": "2026-02-25"
  },
  {
   "region_id": "R05",
   "name": "西双版纳·勐海",
   "area_mu": 18000,
   "yield_ton": 2600,
   "altitude_m": 1650,
   "harvest_start": "2025-11-01",
   "harvest_end": "2026-02-15"
  }
 ],
 "monthly_output": [
  {
   "region_id": "R01",
   "month": "11月",
   "yield_ton": 1828.7
  },
  {
   "region_id": "R01",
   "month": "12月",
   "yield_ton": 1806.6
  },
  {
   "region_id": "R01",
   "month": "次年1月",
   "yield_ton": 964.7
  },
  {
   "region_id": "R02",
   "month": "11月",
   "yield_ton": 1564.3
  },
  {
   "region_id": "R02",
   "month": "12月",
   "yield_ton": 1543.3
  },
  {
   "region_id": "R02",
   "month": "次年1月",
   "yield_ton": 992.4
  },
  {
   "region_id": "R03",
   "month": "11月",
   "yield_ton": 1124.8
  },
  {
   "region_id": "R03",
   "month": "12月",
   "yield_ton": 1319.0
  },
  {
   "region_id": "R03",
   "month": "次年1月",
   "yield_ton": 1156.2
  },
  {
   "region_id": "R04",
   "month": "11月",
   "yield_ton": 967.1
  },
  {
   "region_id": "R04",
   "month": "12月",
   "yield_ton": 1195.0
  },
  {
   "region_id": "R04",
   "month": "次年1月",
   "yield_ton": 937.9
  },
  {
   "region_id": "R05",
   "month": "11月",
   "yield_ton": 983.7
  },
  {
   "region_id": "R05",
   "month": "12月",
   "yield_ton": 917.5
  },
  {
   "region_id": "R05",
   "month": "次年1月",
   "yield_ton": 698.8
  }
 ],
 "stages": [
  {
   "seq": 1,
   "stage": "采摘",
   "days": 2,
   "operation": "人工手摘全红果"
  },
  {
   "seq": 2,
   "stage": "初加工",
   "days": 16,
   "operation": "日晒 / 水洗处理"
  },
  {
   "seq": 3,
   "stage": "仓储静置",
   "days": 14,
   "operation": "恒湿麻袋仓静置养豆"
  },
  {
   "seq": 4,
   "stage": "干线运输",
   "days": 9,
   "operation": "冷链干线段运至烘焙中心"
  },
  {
   "seq": 5,
   "stage": "烘焙",
   "days": 4,
   "operation": "小批量曲线烘焙与冷却"
  }
 ],
 "channels": [
  {
   "channel_id": "C1",
   "name": "到店自提",
   "share_pct": 32,
   "avg_price_yuan": 18
  },
  {
   "channel_id": "C2",
   "name": "外卖配送",
   "share_pct": 28,
   "avg_price_yuan": 24
  },
  {
   "channel_id": "C3",
   "name": "办公团购",
   "share_pct": 18,
   "avg_price_yuan": 20
  },
  {
   "channel_id": "C4",
   "name": "商超货架",
   "share_pct": 14,
   "avg_price_yuan": 16
  },
  {
   "channel_id": "C5",
   "name": "酒店餐饮",
   "share_pct": 8,
   "avg_price_yuan": 32
  }
 ]
};
