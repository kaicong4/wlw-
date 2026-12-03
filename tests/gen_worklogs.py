# -*- coding: utf-8 -*-
"""
按资料库《XXXXX题目-第一组-2026年11月30日工作日志.docx》模板生成 4 份工作日志。

严格套用模板原有版式，只在空白单元格中填写内容：
- 不新增标题行、阶段行、周期说明、填报说明、页脚页码
- 不改动模板的栏目名称、表格结构、签字行文字
- 内容沿用 4 天完成口径（课程周期 5 天，本组 4 天完成，第 5 天答辩机动）
- 填写内容用口语短句，标点只用逗号句号顿号

生成链路：HTML（可复核的源文件） -> convert_doc.py -> DOCX
运行：python tests/gen_worklogs.py
"""
import html
import os
import subprocess
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE_DIR, "docs", "工作日志")
SRC_DIR = os.path.join(OUT_DIR, "_src")
CONVERT = os.path.join(
    os.path.expanduser("~"), ".workbuddy", "plugins", "cache", "workbuddy-builtin",
    "workbuddy-docx", "5.11.3-wb.43806934.gecace0f7.ha395516167d4",
    "skills", "html-to-doc", "scripts", "convert_doc.py",
)

TOPIC = "基于四层联动的物联网安全门禁系统设计与实现"
DESIGN_NAME = "基于四层联动的物联网安全门禁系统设计与实现"
GROUP = "第一组"

# ---------------------------------------------------------------------------
# 4 天内容：仅填写模板原有栏目，不含任何版式信息
# ---------------------------------------------------------------------------
DAYS = [
    {
        "date_cn": "2026 年 11 月 30 日",
        "date_file": "2026年11月30日",
        "done": [
            "题目定的是四层联动门禁，选题论证单和六条要交的东西都写在 docs 里。",
            "拓扑图存了 svg 和 png 两份，四层各一条泳道，右边画了决策回写信任值的反馈线。",
            "模块表列了九个模块，对应四个层的代码文件。",
            "方案设计总览页把图和模块表放一页了，浏览器能直接打开。",
            "定了只用 Python 自带的库，PyCharm 打开就能跑，不用另装东西。",
        ],
        "problems": [
            "没有现成的画图软件，拓扑图是用 svg 手写的。",
            "右侧反馈线的说明字被画布切掉了一半。",
        ],
        "solutions": [
            "用 Chrome 无头导出 png，二倍缩放，字是清楚的。",
            "把反馈线的路径和标签往里挪了，重新导一遍就好了。",
            "四层靠上一层的输出给下一层当证据，这么串起来图就好画了。",
        ],
        "plans": [
            ("把证书脚本跑出来，三张证书用 openssl 验一遍", "开发", "12月1日"),
            ("四个层的代码和主程序写出来，先跑通五个场景", "开发", "12月1日"),
            ("卡库和策略表填好，审计日志格式定下来", "开发", "12月1日"),
        ],
    },
    {
        "date_cn": "2026 年 12 月 1 日",
        "date_file": "2026年12月1日",
        "done": [
            "证书脚本生成了 CA，服务端，客户端三张，openssl 验过都能过。",
            "卡库放了五张卡，张明是管理员，王强是学生，还有一张是注销的。",
            "策略表按四个角色写，学生只进 D01，管理员三个门都能进。",
            "四个层的代码都写完了，采集，传输，分析，决策各一个文件。",
            "主程序把四层串起来，五个场景跑通了，两个放行，重放，篡改，越权都挡住了。",
            "传输那层用 ssl 做双向认证，端口是 8883。",
        ],
        "problems": [
            "主程序一跑报 NameError，L2Message 的类型注解写在导入前面了。",
            "单独测采集层时输出是 eval 出来的，看不懂。",
            "只让服务端验客户端证书，客户端没验服务端，还不算双向。",
        ],
        "solutions": [
            "导入顺序调一下就不报错了，自测换成正规的序列化写法。",
            "两边都加上证书校验才算双向，这块原理又过了一遍。",
        ],
        "plans": [
            ("八个用例写出来跑一遍，结果存成测试报告", "测试", "12月2日"),
            ("写个取证脚本，把 TLS 版本和加密套件记下来", "测试", "12月2日"),
            ("把运行输出存下来，做成四张截图", "测试", "12月2日"),
        ],
    },
    {
        "date_cn": "2026 年 12 月 2 日",
        "date_file": "2026年12月2日",
        "done": [
            "八个用例全过了，两个放行六个拒绝，测试报告存在 logs 里。",
            "TLS 版本，加密套件，客户端证书名都记下来了，没带证书的连不上。",
            "运行输出原样存了三份文本，四张截图对应主程序，八用例，TLS 取证，审计日志。",
            "顺手做了个网页控制台，四层结果一层一层亮，能点用例也能自己刷卡。",
            "又用 PyQt5 做了桌面窗口，八个用例都过了，连续重放也能看出信任值往下掉。",
            "后来换 PySide6 重做了一版，留白多字大，两张窗口截图放在 docs 里。",
        ],
        "problems": [
            "截图第一版只截到一半，下面的图注没了，裁图也没装 Pillow。",
            "离屏截出来的桌面图中文全没显示，是找不到字体。",
            "两个界面库版本不一样，PyQt5 是 Qt5，PySide6 是 Qt6，写法要改。",
        ],
        "solutions": [
            "窗口高度给足，截完再按内容裁掉底部空白，用 zlib 和 struct 自己解 PNG。",
            "字体目录指到系统 Fonts，中文就出来了，两张图重新截过。",
            "界面数据还是走原来那套四层刷卡，没另造一份，截图和日志能对上。",
        ],
        "plans": [
            ("报告写完整，第四章第五章还有附录", "组长", "12月3日"),
            ("截图插进 Word，对着六条要求过一遍", "组长和测试", "12月3日"),
            ("目录补到三级，前面几天的材料都收进报告", "全员", "12月3日"),
        ],
    },
    {
        "date_cn": "2026 年 12 月 3 日",
        "date_file": "2026年12月3日",
        "done": [
            "报告写完了，正文一万三千多字，二十八张表，五张图，八条参考文献。",
            "对着格式要求检查了一遍，都过了，文档和一份 Markdown 备用稿都存好了。",
            "五张图原来被拉成一个尺寸，按各自的宽高比补了高度。",
            "目录补了一次，三级小节都进去了，页码让 Word 自己更新。",
            "选题论证单，拓扑图，模块表，截图清单这些前几天的材料都合进报告了。",
            "今天这份日志也填完了，报告全文另外存了一份 html。",
        ],
        "problems": [
            "排版检查报了三段太长，还有几节开头缺导语。",
            "目录只到二级，页码也不对，三级小节没进去。",
            "两处简化得写清楚，卡和读卡器共用一个 seed，信任衰减没严格生效。",
            "两张表的信任值对不上，是不同批次跑出来的。",
        ],
        "solutions": [
            "长段拆开，该补的导语补上，再查一遍就过了。",
            "目录改到三级，给小节加了锚点，页码让文档打开时自己刷新。",
            "两处简化都写进第六章了，也写了以后怎么改。",
            "表里的差异注明了批次不同，不是数据写错。",
        ],
        "plans": [
            ("答辩片子做出来，组里先过一遍", "全员", "12月4日前"),
            ("现场答辩，五分钟内讲完", "全员", "12月4日"),
            ("按老师意见改报告，封面补姓名学号，交纸质版", "组长", "答辩后一天内"),
        ],
    },
]

CSS = """
body { font-family: "SimSun", "宋体", serif; font-size: 11pt; line-height: 1.6;
       color: #1A1A1A; max-width: 16cm; margin: 0 auto; }
h1 { font-family: "SimHei", "黑体", sans-serif; font-size: 16pt; font-weight: 700;
     text-align: center; text-indent: 0; margin: 0 0 6pt; }
h2 { font-family: "SimHei", "黑体", sans-serif; font-size: 12.5pt; font-weight: 700;
     text-align: left; text-indent: 0; margin: 13pt 0 6pt; }
p { font-family: "SimSun", "宋体", serif; font-size: 10.5pt; text-indent: 0;
    line-height: 1.6; margin: 4pt 0; }
.sub { text-align: center; font-size: 9.5pt; margin: 0 0 12pt; }
table { border-collapse: collapse; width: 100%; margin: 6pt 0 10pt; }
th { font-family: "SimHei", "黑体", sans-serif; font-size: 10pt; font-weight: 700;
     border: 1px solid #000000; padding: 5px; text-align: center; text-indent: 0;
     line-height: 1.45; }
td { font-family: "SimSun", "宋体", serif; font-size: 10pt; color: #1A1A1A;
     border: 1px solid #000000; padding: 5px; text-align: left; text-indent: 0;
     line-height: 1.55; vertical-align: top; }
td.lbl { width: 20%; }
td.k { width: 16%; font-family: "SimHei", "黑体", sans-serif; }
td.no { width: 8%; text-align: center; }
td.who { width: 18%; }
td.when { width: 20%; }
p.cell { font-size: 10pt; line-height: 1.55; margin: 2pt 0; }
.sign { margin-top: 14pt; }
"""

PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="docx-page-size" content="A4">
<title>%%TITLE%%</title>
<style>%%CSS%%</style>
</head>
<body>
<section role="body">
<h1>《网络安全》课程设计　工作日志</h1>
<p class="sub">合肥职业技术学院 · 信息工程与传媒学院　　25物联网工程本科班　　指导教师：梁胜</p>

<table>
  <tbody>
    <tr><td class="k">组　　别</td><td>第    组（共  人）</td><td class="k">组 长</td><td></td></tr>
    <tr><td class="k">组员姓名</td><td colspan="3"></td></tr>
    <tr><td class="k">选题名称</td><td colspan="3">%%TOPIC%%</td></tr>
    <tr><td class="k">记录日期</td><td>%%DATE_CN%%</td><td class="k">记录人</td><td></td></tr>
  </tbody>
</table>

<h2>一、今日工作内容记录</h2>
<table>
  <tbody>
    <tr><td class="lbl">完成事项<br>（逐条写清：做了什么、做到什么程度）</td><td>%%DONE%%</td></tr>
    <tr><td class="lbl">遇到的问题<br>（卡在哪一步、报什么错）</td><td>%%PROBLEMS%%</td></tr>
    <tr><td class="lbl">解决方式与收获<br>（怎么解决的、谁解决的）</td><td>%%SOLUTIONS%%</td></tr>
  </tbody>
</table>

<h2>二、下一步工作计划</h2>
<table>
  <thead>
    <tr><th class="no">序号</th><th>计划事项（下次课前要完成什么）</th><th class="who">负责人</th><th class="when">计划完成时间</th></tr>
  </thead>
  <tbody>
%%PLANS%%
  </tbody>
</table>

<h2>三、教师检查意见</h2>
<p>　</p>
<p class="sign">教师签字：________________　　日期：2026 年 ____ 月 ____ 日</p>
</section>
</body>
</html>
"""


def esc(s):
    return html.escape(s, quote=False)


def paras(items):
    """把内容写成单元格内的普通段落，不加序号和列表样式。"""
    return "".join(f'<p class="cell">{esc(x)}</p>' for x in items)


def build_html(day):
    plans = "\n".join(
        f'    <tr><td class="no">{i}</td><td>{esc(t)}</td>'
        f'<td class="who">{esc(who)}</td><td class="when">{esc(when)}</td></tr>'
        for i, (t, who, when) in enumerate(day["plans"], 1)
    )
    title = f'{DESIGN_NAME}-{GROUP}-{day["date_file"]}工作日志'
    return (PAGE
            .replace("%%TITLE%%", esc(title))
            .replace("%%CSS%%", CSS)
            .replace("%%TOPIC%%", esc(TOPIC))
            .replace("%%DATE_CN%%", esc(day["date_cn"]))
            .replace("%%DONE%%", paras(day["done"]))
            .replace("%%PROBLEMS%%", paras(day["problems"]))
            .replace("%%SOLUTIONS%%", paras(day["solutions"]))
            .replace("%%PLANS%%", plans))


def main():
    os.makedirs(SRC_DIR, exist_ok=True)
    if not os.path.exists(CONVERT):
        print(f"[ERROR] 转换脚本不存在: {CONVERT}")
        sys.exit(1)
    print(f"转换脚本: {CONVERT}\n")
    for day in DAYS:
        fname = f'{DESIGN_NAME}-{GROUP}-{day["date_file"]}工作日志'
        html_path = os.path.join(SRC_DIR, fname + ".html")
        docx_path = os.path.join(OUT_DIR, fname + ".docx")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(build_html(day))
        cmd = [sys.executable, CONVERT, "--html", html_path, "--output", docx_path,
               "--no-verify"]
        r = subprocess.run(cmd, capture_output=True, timeout=120)
        if not os.path.exists(docx_path):
            print(f"[FAIL] {fname}\n{r.stdout.decode(errors='ignore')[-500:]}\n"
                  f"{r.stderr.decode(errors='ignore')[-500:]}")
            sys.exit(1)
        print(f'OK  {day["date_file"]}  ->  {os.path.getsize(docx_path)//1024} KB')
    print("\n4 份工作日志已生成（模板版式，仅填内容）。HTML 源文件在 docs/工作日志/_src/。")


if __name__ == "__main__":
    main()
