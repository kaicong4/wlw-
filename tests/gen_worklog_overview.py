# -*- coding: utf-8 -*-
"""生成「四天工作日志总览.html」：把 4 份日志的阶段、产出、问题与计划同页可视化。

口径：课程设计周期 5 天（11-30 ~ 12-04 / 五个阶段），本组 4 天完成（11-30 ~ 12-03），
      第 5 天 12-04 为答辩与机动日，不单独填报日志；阶段 01+02 合并到第 1 天。

数据来源与 gen_worklogs.py 完全相同，保证总览与 DOCX 内容一致。
运行：python tests/gen_worklog_overview.py
"""
import html
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gen_worklogs import DAYS, DESIGN_NAME, GROUP  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE_DIR, "docs", "工作日志", "四天工作日志总览.html")

CSS = """
* { box-sizing: border-box; }
body { margin:0; padding:36px 28px 60px; background:#F5F7FA; color:#1A2332;
       font-family:"Microsoft YaHei","PingFang SC","Segoe UI",sans-serif; line-height:1.7; }
.wrap { max-width:1080px; margin:0 auto; }
.head { background:#fff; border:1px solid #E2E8F0; border-radius:12px;
        padding:26px 30px; margin-bottom:22px; box-shadow:0 1px 3px rgba(20,40,80,.05); }
.head h1 { margin:0 0 8px; font-size:24px; color:#1F4E79; letter-spacing:.5px; }
.head .sub { color:#5A6B80; font-size:13.5px; margin:0; }
.head .lead { color:#1F4E79; font-size:13.5px; margin:10px 0 0;
              background:#F0F6FC; border-left:3px solid #1F4E79; padding:8px 12px; border-radius:0 6px 6px 0; }
.head .meta { margin-top:14px; display:flex; flex-wrap:wrap; gap:10px; }
.chip { display:inline-block; background:#EEF4FB; color:#1F4E79; border:1px solid #D6E4F3;
        border-radius:20px; padding:4px 13px; font-size:12.5px; }
.chip.warn { background:#FFF7E8; color:#9A6400; border-color:#F3DFB4; }
.chip.ok { background:#ECF7F1; color:#1E7A52; border-color:#C9E7D7; }
.timeline { display:flex; gap:8px; margin:0 0 22px; }
.tnode { flex:1; background:#fff; border:1px solid #E2E8F0; border-top:3px solid #1F4E79;
         border-radius:8px; padding:12px 10px; text-align:center; }
.tnode .d { font-size:12px; color:#5A6B80; }
.tnode .s { font-size:13.5px; font-weight:700; color:#1F4E79; margin-top:3px; }
.tnode .o { font-size:11.5px; color:#7A8899; margin-top:5px; line-height:1.45; }
.tnode.rest { border-top:3px dashed #B6C2D1; background:#FAFBFC; }
.tnode.rest .s { color:#7A8899; }
.tnode.rest .o { color:#9AA5B1; }
.card { background:#fff; border:1px solid #E2E8F0; border-radius:12px; margin-bottom:20px;
        overflow:hidden; box-shadow:0 1px 3px rgba(20,40,80,.05); }
.chead { display:flex; align-items:center; gap:14px; padding:16px 24px;
         background:linear-gradient(90deg,#F0F6FC,#FFFFFF); border-bottom:1px solid #E2E8F0; }
.badge { background:#1F4E79; color:#fff; border-radius:6px; padding:5px 12px;
         font-size:13px; font-weight:700; white-space:nowrap; }
.chead h2 { margin:0; font-size:17px; color:#16324F; }
.chead .date { margin-left:auto; color:#5A6B80; font-size:13px; white-space:nowrap; }
.cbody { padding:18px 24px 22px; }
.sec { margin-bottom:16px; }
.sec:last-child { margin-bottom:0; }
.sec h3 { margin:0 0 8px; font-size:13.5px; color:#1F4E79; display:flex; align-items:center; gap:8px; }
.sec h3::before { content:""; width:4px; height:14px; background:#1F4E79; border-radius:2px; }
.sec.problem h3 { color:#B83232; }
.sec.problem h3::before { background:#B83232; }
.sec.solve h3 { color:#1E7A52; }
.sec.solve h3::before { background:#1E7A52; }
ul { margin:0; padding-left:20px; }
li { font-size:13px; color:#2C3A4B; margin-bottom:5px; }
table.plan { width:100%; border-collapse:collapse; font-size:12.5px; }
table.plan th { background:#EEF4FB; color:#1F4E79; font-weight:700; text-align:left;
                padding:7px 10px; border:1px solid #DCE5EF; }
table.plan td { padding:7px 10px; border:1px solid #DCE5EF; color:#2C3A4B; vertical-align:top; }
table.plan td.c { text-align:center; white-space:nowrap; color:#5A6B80; }
.foot { background:#fff; border:1px solid #E2E8F0; border-radius:12px; padding:20px 26px;
        font-size:13px; color:#3B4B5E; }
.foot h3 { margin:0 0 10px; font-size:14px; color:#1F4E79; }
.foot code { background:#F4F6F8; padding:1px 5px; border-radius:3px; font-size:12px; }
@media print { body { background:#fff; padding:0; } .card,.head,.foot { box-shadow:none; } }
"""


def esc(s):
    return html.escape(s, quote=False)


def card(day, idx):
    items = ""
    for label, key, cls in (("完成事项", "done", ""),
                            ("遇到的问题", "problems", "problem"),
                            ("解决方式与收获", "solutions", "solve")):
        lis = "".join(f"<li>{esc(x)}</li>" for x in day[key])
        items += f'<div class="sec {cls}"><h3>{label}（{len(day[key])} 条）</h3><ul>{lis}</ul></div>'
    rows = "".join(
        f'<tr><td class="c">{i}</td><td>{esc(t)}</td><td class="c">{esc(who)}</td>'
        f'<td class="c">{esc(when)}</td></tr>'
        for i, (t, who, when) in enumerate(day["plans"], 1)
    )
    plan = ('<div class="sec"><h3>下一步工作计划</h3><table class="plan">'
            '<thead><tr><th style="width:52px">序号</th><th>计划事项</th>'
            '<th style="width:150px">负责人</th><th style="width:150px">计划完成时间</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')
    return f"""
<div class="card">
  <div class="chead"><span class="badge">第 {idx} 天</span>
    <h2>{esc(day['stage'])}</h2>
    <span class="date">{esc(day['date_cn'])}　{esc(day['weekday'])}</span></div>
  <div class="cbody">{items}{plan}</div>
</div>"""


def main():
    nodes = "".join(
        f'<div class="tnode"><div class="d">第 {i} 天 · {esc(d["date_file"])}</div>'
        f'<div class="s">{esc(d["stage"].split("　")[-1])}</div>'
        f'<div class="o">{esc(d["phase_out"].replace("阶段输出：", ""))}</div></div>'
        for i, d in enumerate(DAYS, 1)
    )
    # 课程周期第 5 天：虚化节点，明确「机动/答辩、不填日志」
    nodes += ('<div class="tnode rest"><div class="d">第 5 天 · 2026年12月4日</div>'
              '<div class="s">答辩 / 机动</div>'
              '<div class="o">课程周期第 5 天<br>不单独填报日志</div></div>')
    cards = "".join(card(d, i) for i, d in enumerate(DAYS, 1))
    doc = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>四天工作日志总览 · {esc(DESIGN_NAME)}</title>
<style>{CSS}</style></head><body><div class="wrap">
<div class="head">
  <h1>《物联网信息安全技术》课程设计　四天工作日志总览</h1>
  <p class="sub">合肥职业技术学院 · 信息工程与传媒学院　　25 物联网工程本科班　　指导教师：梁胜</p>
  <p class="lead">课程设计周期为 5 天（2026-11-30 ~ 12-04，对应 PPT 五个阶段）；本组 4 天完成全部工作（11-30 ~ 12-03），阶段 01 选题论证与阶段 02 方案设计合并到第 1 天，阶段 03 / 04 / 05 各占一天。第 5 天 12-04 仅用于现场答辩与机动，不再单独填报日志。</p>
  <div class="meta">
    <span class="chip">选题：基于四层联动的物联网安全门禁系统设计与实现（L1→L2→L3→L4）</span>
    <span class="chip">组名：{esc(GROUP)}（模板示例，按实际替换）</span>
    <span class="chip ok">4 份日志 · 覆盖 5 个阶段 · 提前 1 天完成</span>
    <span class="chip warn">每日 18:00 前由组长填报 → lear22@163.com</span>
  </div>
</div>
<div class="timeline">{nodes}</div>
{cards}
<div class="foot">
  <h3>填报与提交提醒</h3>
  <p>1. 4 份 DOCX 与本页面内容一一对应，命名格式「设计名称+组名+日期工作日志」，每天 18:00 前由组长发至 <code>lear22@163.com</code>；12-04 为答辩机动日，不填日志。</p>
  <p>2. 提交前请补填：组别、组长、组员姓名、记录人、文件名中的组名；教师检查意见与签字栏由指导教师填写。</p>
  <p>3. 日志内容均可与过程性文件核对：<code>logs/stdout_*.txt</code>、<code>logs/test_report.json</code>（8/8 PASS）、<code>logs/tls_probe.json</code>、<code>screenshots/</code>、报告 DOCX。</p>
  <p>4. 复现：<code>python tests/gen_worklogs.py</code> 生成 4 份 DOCX；<code>python tests/gen_worklog_overview.py</code> 重新生成本页。</p>
</div>
</div></body></html>"""
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(doc)
    print(f"已生成: {OUT}  ({os.path.getsize(OUT)//1024} KB)")


if __name__ == "__main__":
    main()
