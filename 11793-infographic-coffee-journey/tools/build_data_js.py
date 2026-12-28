#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 02_inputs/data/ 下的 CSV/JSON 打包成 03_reference_app/data.js（内嵌数据，file:// 直接打开也不跨域）。
用法: python3 tools/build_data_js.py [--data 02_inputs/data] [--out 03_reference_app/data.js]
"""
import argparse, csv, json, os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_csv(path, int_fields=(), float_fields=()):
    rows = []
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            for k in int_fields:
                if k in r: r[k] = int(r[k])
            for k in float_fields:
                if k in r: r[k] = float(r[k])
            rows.append(r)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=os.path.join(ROOT, "02_inputs", "data"))
    ap.add_argument("--out", default=os.path.join(ROOT, "03_reference_app", "data.js"))
    a = ap.parse_args()
    d = {
        "params": json.load(open(os.path.join(a.data, "params.json"), encoding="utf-8")),
        "regions": read_csv(os.path.join(a.data, "regions.csv"), int_fields=("area_mu", "yield_ton", "altitude_m")),
        "monthly_output": read_csv(os.path.join(a.data, "monthly_output.csv"), float_fields=("yield_ton",)),
        "stages": read_csv(os.path.join(a.data, "stages.csv"), int_fields=("seq", "days")),
        "channels": read_csv(os.path.join(a.data, "channels.csv"), int_fields=("share_pct", "avg_price_yuan")),
    }
    body = json.dumps(d, ensure_ascii=False, indent=1)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("/* 由 tools/build_data_js.py 从 02_inputs/data/ 生成，请勿手改（改数据请改 CSV 后重跑）。 */\n")
        f.write("window.INFOGRAPHIC_DATA = " + body + ";\n")
    print("built %s (%d bytes)" % (os.path.relpath(a.out, ROOT), os.path.getsize(a.out)))


if __name__ == "__main__":
    main()
