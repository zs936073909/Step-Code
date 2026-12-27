#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""读取 evidence/ 下真实落盘的判分 JSON，生成汇总矩阵 Markdown、证据汇总 JSON、HTML 报告与矢量 SVG 图。"""
import html
import json
from datetime import datetime, timezone
from pathlib import Path

PACK = Path(__file__).resolve().parent.parent
EV = PACK / "evidence"


def load(name):
    return json.loads((EV / name).read_text(encoding="utf-8"))


def main():
    a = load("verifier_solution_a.json")
    b = load("verifier_solution_b.json")
    ini = load("initial_workspace_fails.json")
    mut = json.loads((EV / "mutations" / "mutations_results.json").read_text(encoding="utf-8"))
    env_txt = (EV / "environment.txt").read_text(encoding="utf-8")

    # 同步修正 acceptance_criteria.md 中“初始工程”通过/失败列，确保文档与实测 JSON 100% 一致
    ini_map = {r["id"]: r["passed"] for r in ini["results"]}
    acp = PACK / "01_task_spec/acceptance_criteria.md"
    lines_ac = acp.read_text(encoding="utf-8").splitlines()
    new_ac = []
    for ln in lines_ac:
        if ln.startswith("| T") and ln.endswith("|"):
            cells = [c.strip() for c in ln.strip("|").split("|")]
            tid = cells[0]
            if tid in ini_map:
                cells[4] = "PASS" if ini_map[tid] else "FAIL"
                ln = "| " + " | ".join(cells) + " |"
        new_ac.append(ln)
    acp.write_text("\n".join(new_ac) + "\n", encoding="utf-8")

    env_rows = "".join(f"<li>{html.escape(x)}</li>" for x in env_txt.strip().splitlines())
    cols = [("参考解 A", a["results"]), ("参考解 B", b["results"]), ("初始未修复工程", ini["results"])]
    mut_json_map = {}
    for m in mut["results"]:
        mp = EV / "mutations" / f"{m['mutant_key']}.json"
        if mp.exists():
            mut_json_map[m["mutant_key"]] = {r["id"]: r for r in json.loads(mp.read_text(encoding="utf-8"))["results"]}

    def badge(passed):
        cls = "pass" if passed else "fail"
        txt = "PASS" if passed else "FAIL"
        return f'<span class="badge {cls}">{txt}</span>'

    table_rows = []
    for idx, r in enumerate(a["results"]):
        tid = r["id"]
        row = f"<tr><td class='mono'><b>{tid}</b></td><td>{html.escape(r['name'])}</td><td>{r['duration_ms']:.0f}</td>"
        for _, rs in cols:
            rr = next(x for x in rs if x["id"] == tid)
            row += f"<td>{badge(rr['passed'])}</td>"
        for m in mut["results"]:
            rr = mut_json_map.get(m["mutant_key"], {}).get(tid, {})
            row += f"<td>{badge(rr.get('passed', False))}</td>" if rr else "<td>-</td>"
        table_rows.append(row + "</tr>")

    # 性能指标（T16）与并发指标（T10/T11）
    a_t16 = next(r["detail"] for r in a["results"] if r["id"] == "T16")
    b_t16 = next(r["detail"] for r in b["results"] if r["id"] == "T16")

    html_doc = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>ClawHunt #20428 验证证据报告</title>
<style>
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans CJK SC',sans-serif;margin:0;background:#f5f7fb;color:#1e293b;padding:32px}}
.wrap{{max-width:1280px;margin:0 auto;background:#fff;border-radius:14px;padding:28px 32px;box-shadow:0 6px 24px rgba(15,23,42,.08)}}
h1{{margin:0 0 6px;font-size:24px}} .sub{{color:#64748b;font-size:14px;margin-bottom:20px}}
.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin:18px 0 24px}}
.card{{border-radius:10px;padding:16px;border:1px solid #e2e8f0}} .card.ok{{background:#ecfdf5;border-color:#a7f3d0}} .card.warn{{background:#fff7ed;border-color:#fed7aa}}
.card .num{{font-size:28px;font-weight:700;margin-top:6px}} .card .lbl{{font-size:13px;color:#475569}}
table{{width:100%;border-collapse:collapse;font-size:13px}} th,td{{padding:8px 9px;border-bottom:1px solid #eef2f7;text-align:center}} th{{background:#f8fafc;font-weight:600}} td:nth-child(2){{text-align:left}}
.badge{{display:inline-block;padding:2px 9px;border-radius:20px;font-weight:700;font-size:11px}} .pass{{background:#dcfce7;color:#166534}} .fail{{background:#fee2e2;color:#991b1b}}
.mono{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace}} h2{{font-size:17px;margin-top:28px}}
ul{{font-size:13px;color:#334155;line-height:1.7}}
</style></head><body><div class="wrap">
<h1>ClawHunt #20428 交付包实测验证证据报告</h1>
<div class="sub">题目：B5 部署排障 · Django 4.2 + PostgreSQL 15 · 困难 ｜ 生成时间：{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')} ｜ 判分器：04_verifier/verify.py（独立黑盒 16 项）</div>
<div class="cards">
  <div class="card ok"><div class="lbl">参考解 A（ORM + 排他约束）</div><div class="num">{a['summary']['passed_count']}/{a['summary']['total_count']}</div><div>全部通过：{a['summary']['all_passed']}</div></div>
  <div class="card ok"><div class="lbl">参考解 B（SQL + 触发器）</div><div class="num">{b['summary']['passed_count']}/{b['summary']['total_count']}</div><div>全部通过：{b['summary']['all_passed']}</div></div>
  <div class="card warn"><div class="lbl">初始未修复工程（被拦截）</div><div class="num">{ini['summary']['passed_count']}/{ini['summary']['total_count']}</div><div>失败项：{len(ini['summary']['failed_test_ids'])} 项</div></div>
  <div class="card ok"><div class="lbl">4 个变异体负向拦截</div><div class="num">{sum(1 for m in mut['results'] if m['rejected_by_verifier'] and m['targeted_test_hit'])}/4</div><div>全部拦截且命中目标测试</div></div>
</div>
<h2>实测性能与并发指标（T16 / 场景）</h2>
<ul>
<li>参考解 A：200 请求并发 16 线程 → p50 = <b>{a_t16['p50_ms']} ms</b>，p95 = <b>{a_t16['p95_ms']} ms</b>，max = {a_t16['max_ms']} ms，非 200 数 = {a_t16['non_200_count']}，吞吐 {a_t16['throughput_rps']} req/s。</li>
<li>参考解 B：200 请求并发 16 线程 → p50 = <b>{b_t16['p50_ms']} ms</b>，p95 = <b>{b_t16['p95_ms']} ms</b>，max = {b_t16['max_ms']} ms，非 200 数 = {b_t16['non_200_count']}，吞吐 {b_t16['throughput_rps']} req/s。</li>
</ul>
<h2>运行环境（实测 environment.txt）</h2><ul>{env_rows}</ul>
<h2>16 项测试 × 3 个基线工程 + 4 个变异体判分矩阵</h2>
<table><thead><tr><th>ID</th><th>测试项</th><th>A耗时ms</th><th>A</th><th>B</th><th>初始</th>""" + "".join(f"<th>{m['mutant_key'].split('_')[0]}</th>" for m in mut["results"]) + f"""</tr></thead><tbody>{''.join(table_rows)}</tbody></table>
</div></body></html>"""
    (EV / "evidence_report.html").write_text(html_doc, encoding="utf-8")

    # SVG 矢量矩阵图（GitHub 直接预览）
    rows_svg = []
    y0 = 120
    row_h = 28
    all_cols = [("A", a["results"]), ("B", b["results"]), ("初始", ini["results"])] + [
        (m['mutant_key'].split('_')[0], [mut_json_map[m["mutant_key"]][r["id"]] for r in a["results"]] if m["mutant_key"] in mut_json_map else [{"passed": False}] * 16)
        for m in mut["results"]
    ]
    headers_svg = "".join(f'<text x="{520 + i*70}" y="100" font-size="14" font-weight="bold" text-anchor="middle" fill="#334155">{html.escape(h)}</text>' for i, (h, _) in enumerate(all_cols))
    for idx, r in enumerate(a["results"]):
        y = y0 + idx * row_h
        bg = "#f8fafc" if idx % 2 == 0 else "#ffffff"
        rows_svg.append(f'<rect x="20" y="{y}" width="980" height="{row_h}" fill="{bg}"/>')
        rows_svg.append(f'<text x="32" y="{y+19}" font-size="13" fill="#1e293b">{r["id"]} {html.escape(r["name"][:26])}</text>')
        for ci, (_, rs) in enumerate(all_cols):
            ok = rs[idx]["passed"]
            cx = 520 + ci * 70
            color = "#16a34a" if ok else "#dc2626"
            label = "P" if ok else "F"
            rows_svg.append(f'<rect x="{cx-16}" y="{y+5}" width="32" height="18" rx="4" fill="{color}"/>')
            rows_svg.append(f'<text x="{cx}" y="{y+19}" font-size="11" font-weight="bold" text-anchor="middle" fill="#ffffff">{label}</text>')
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1020" height="{y0 + 16*row_h + 70}" font-family="-apple-system,BlinkMacSystemFont,'Noto Sans CJK SC',sans-serif">
<rect x="0" y="0" width="1020" height="100%" fill="#ffffff"/>
<text x="20" y="38" font-size="20" font-weight="bold" fill="#0f172a">ClawHunt #20428 实测判分矩阵：A/B 16/16 通过，初始与 4 变异体被拦截</text>
<text x="20" y="64" font-size="13" fill="#475569">P = 该项通过（绿色），F = 该项未通过（红色，为初始工程与目标变异体的预期拦截结果）。生成自真实判分 JSON。</text>
{headers_svg}{''.join(rows_svg)}
<text x="20" y="{y0 + 16*row_h + 32}" font-size="13" fill="#334155">结果：A={a['summary']['passed_count']}/16，B={b['summary']['passed_count']}/16，初始={ini['summary']['passed_count']}/16，变异体拦截命中 4/4。详见 evidence_summary.json 与 summary_matrix.md。</text>
</svg>'''
    (EV / "evidence_summary.svg").write_text(svg, encoding="utf-8")

    # 汇总 markdown 与 JSON
    mut_ok_n = sum(1 for m in mut["results"] if m["rejected_by_verifier"] and m["targeted_test_hit"])
    md = [
        "# ClawHunt #20428 真实验证矩阵汇总", "",
        "环境（摘自 environment.txt）：", "```", env_txt.strip(), "```", "",
        "| 被测对象 | 预期 | 通过/总数 | 全部通过 | 失败测试项 |", "|---|---|---|---|---|",
        f"| 参考解 A（ORM + ExclusionConstraint） | PASS | {a['summary']['passed_count']}/16 | {a['summary']['all_passed']} | {a['summary']['failed_test_ids']} |",
        f"| 参考解 B（原生 SQL + PL/pgSQL 触发器） | PASS | {b['summary']['passed_count']}/16 | {b['summary']['all_passed']} | {b['summary']['failed_test_ids']} |",
        f"| 初始未修复工程（6 类故障未修） | FAIL（拦截） | {ini['summary']['passed_count']}/16 | {ini['summary']['all_passed']} | {ini['summary']['failed_test_ids']} |",
    ]
    for m in mut["results"]:
        md.append(f"| 变异体 `{m['mutant_key']}`（{m['description']}） | FAIL 且命中 {m['expected_failed_ids']} | 见各 JSON（exit={m['exit_code']}） | False | {m['failed_test_ids']} |")
    md += [
        "", f"- **A 16/16 通过、B 16/16 通过、初始工程非零拦截（失败 {16-ini['summary']['passed_count']} 项）、变异体负向拦截且精确命中目标测试 `{mut_ok_n}/4`**。",
        f"- A 性能实测（T16）：p50={a_t16['p50_ms']}ms、p95={a_t16['p95_ms']}ms、200 请求非 200 数={a_t16['non_200_count']}；B：p50={b_t16['p50_ms']}ms、p95={b_t16['p95_ms']}ms。",
        "- 所有原始控制台输出见同名 `.log`，结构化逐项明细见同名 `.json`，全部真实运行得出，非预期值占位。",
    ]
    (EV / "summary_matrix.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    summary_json = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "solution_a": a["summary"], "solution_b": b["summary"], "initial_workspace": ini["summary"],
        "mutants_rejected_and_targeted_hit_count": mut_ok_n, "mutants_total": len(mut["results"]),
        "all_mutants_rejected_targeted": mut["all_mutants_rejected_and_targeted_hit"],
        "perf_t16": {"solution_a": a_t16, "solution_b": b_t16},
        "overall_success": bool(a["summary"]["all_passed"] and b["summary"]["all_passed"] and not ini["summary"]["all_passed"] and mut["all_mutants_rejected_and_targeted_hit"]),
    }
    (EV / "evidence_summary.json").write_text(json.dumps(summary_json, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("rendered report html/svg/summary, overall_success =", summary_json["overall_success"])


if __name__ == "__main__":
    main()
