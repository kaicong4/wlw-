# 基于四层联动的物联网安全门禁系统 —— 程序源文件说明

《物联网信息安全技术》课程设计 · 选题1：L1→L2→L3→L4 全层联动

## 一、运行环境与依赖

- Python 3.8+（核心程序已在 Python 3.13 / 3.14 实测通过），**核心四层代码零第三方依赖**，仅用标准库。
- 三个演示入口的依赖：`visual_demo.py`（网页版）零第三方依赖；`desktop_gui.py` 需 PyQt5 5.15.11（Qt 5.15.2）；`desktop_pyside6.py` 需 PySide6 6.12.1（Qt 6.12.1）。后两者均已装在 Python 3.13 与 PyCharm SDK 3.14。
- 数据层 `repository.py` 需 `pymysql==1.1.1`（已装在 3.13 与 3.14）才能连远程 MySQL；缺少该库或服务端未给本机 IP 授权时，自动回退到 `data/wlw_local.db`（标准库 sqlite3），功能等价但界面会明确标注「本地回退库」，不会假装连的是远程库。
- openssl（仅"重新生成证书"时需要；已附证书，运行程序无需 openssl）。
- IDE：PyCharm（项目 SDK 为 Python 3.14），直接打开本项目目录，运行 `main.py`、`desktop_gui.py` 或 `desktop_pyside6.py` 即可。

## 二、运行方法

```bash
# 1. 演示：五种典型场景四层联动
python main.py

# 2. 自动化测试：8 个用例，输出 PASS/FAIL 并写测试报告
python tests/test_runner.py

# 3. TLS 取证：捕获 TLS 版本/加密套件，验证 mTLS 拒绝无证书客户端
python tests/tls_probe.py

# 4. 生成实测运行截图（需本机 Chrome/Edge，仅此步骤需要浏览器）
python tests/gen_screenshots.py

# 5. 从报告 HTML 全文生成 Markdown 备用稿
python tests/gen_report_md.py

# 6. 生成 4 天工作日志（课程周期 5 天，本组 4 天完成；DOCX + HTML 源文件）
python tests/gen_worklogs.py

# 7. 生成四天工作日志总览页（含第 5 天答辩机动节点）
python tests/gen_worklog_overview.py

# 8. 完善报告目录（三级标题、页码域、TOC \o "1-3"）
python tests/enhance_toc.py

# 9. 启动网页可视化控制台（浏览器自动打开 127.0.0.1:8080）
python visual_demo.py
#    可选参数：--port 8081 指定端口，--no-browser 不自动打开浏览器

# 10. 启动 PyQt5 桌面可视化控制台（单进程，不启服务、不打开浏览器）
python desktop_gui.py
#    --list 列出用例 / --verify 无界面实跑 8 用例与信任联动链
#    --pre TC02 --case TC01 --shot docs/放行态.png 自动执行并截图

# 11. 启动 Apple 风格桌面控制台（PySide6，推荐答辩投屏）
python desktop_pyside6.py
#    主界面用输入框手动填卡号与门号，顶部可切到「用户与权限」管理页
#    --uid A1B2C3D4E5F60003 --door D01 手动输入刷卡
#    --page manage 直接打开用户与权限页
#    --list / --verify；--pre TC02 --case TC01 --shot docs/放行态.png

# 12. （可选）重新生成自签名证书
bash certs/gen_certs.sh
```

## 三、程序源文件清单

| 序号 | 文件名 | 功能说明 | 对应层/知识域 |
| --- | --- | --- | --- |
| 1 | config.py | 全局配置：证书/数据路径、信任参数、决策常量 | 全局 |
| 2 | common.py | 四层间统一报文结构（CardEvent/L2Message/AnalysisResult/Decision） | 全局 |
| 3 | l1_perception.py | RFID 采集、曼彻斯特编码、挑战-应答认证、防重放 | L1 ① |
| 4 | l2_transport.py | TLS 双向认证通道、MQTT 主题封装、HMAC 消息认证 | L2 ④ |
| 5 | l3_analysis.py | SHA-256 摘要、HMAC 校验、Beta 分布动态信任计算 | L3 ⑦⑧ |
| 6 | l4_decision.py | PKI 身份校验、RBAC 策略、多因素联动决策 | L4 ⑩ |
| 7 | main.py | 主程序：装配四层，提供刷卡联动入口与演示 | 联动 |
| 8 | tests/test_runner.py | 8 个自动化测试用例与结果记录 | 测试 |
| 9 | tests/tls_probe.py | TLS 版本/套件取证、mTLS 负向测试 | 测试 |
| 10 | tests/gen_screenshots.py | 读取真实 stdout 渲染终端风格实测截图（含纯标准库 PNG 裁剪） | 测试 |
| 11 | tests/gen_report_md.py | 从报告 HTML 全文生成 Markdown 备用稿（纯标准库） | 报告 |
| 12 | tests/enhance_toc.py | 完善 Word 目录：三级标题入目录、TOC 域扩到 1-3 级、页码缓存修正、updateFields | 报告 |
| 13 | tests/gen_worklogs.py | 按资料库模板生成 4 天工作日志 DOCX + HTML 源文件（课程周期 5 天、本组 4 天完成） | 过程性文件 |
| 14 | tests/gen_worklog_overview.py | 生成四天工作日志总览页（数据源与日志 DOCX 一致） | 过程性文件 |
| 15 | certs/gen_certs.sh | 自签名 CA/服务端/客户端证书生成脚本 | 过程性文件 |
| 16 | visual_demo.py | 可视化控制台后端：标准库 HTTP 服务，复用 main.AccessSystem 真实四层链路，提供用例/自定义刷卡/重置 API | 演示 |
| 17 | web/index.html | 可视化控制台前端：四层逐层点亮、门开合动画、动态信任仪表、8 用例与联动演示、实时审计日志 | 演示 |
| 18 | desktop_gui.py | PyQt5 桌面可视化控制台：四层逐层点亮、门开合、信任仪表、TC01~TC08、自定义刷卡、自动演示、连续重放联动、实时日志、离屏截图与无界面验收 | 演示 |
| 19 | desktop_pyside6.py | Apple 风格桌面控制台：PySide6 + 无边框自绘顶栏、渐变门禁产品图、四层浅灰卡片淡入、信任仪表、报文详情弹窗、场景胶囊、极简日志；主界面刷卡输入框 + 用户与权限管理页（身份/权限/有效期/状态增删改查）、数据源状态与一键重连、离屏截图与无界面验收 | 演示 |
| 20 | db_config.py | 远程 MySQL 连接配置（地址、库、账号、口令、超时），支持环境变量覆盖，凭据不散落在业务代码里 | 数据层 |
| 21 | repository.py | 统一数据访问层：MySQL 优先 + SQLite 回退、自动建表与种子导入、内存缓存写穿透、卡片/策略 CRUD、审计记录入库、一键重连与数据回迁 | 数据层 |

## 四、四层联动数据流

```
刷卡 → [L1] RFID采集+挑战应答 → CardEvent
     → [L2] MQTT(topic/qos)封装 + HMAC + mTLS加密 → L2Message(密文)
     → [L3] SHA-256摘要 + HMAC校验 + 动态信任计算 → AnalysisResult
     → [L4] 证书身份 + RBAC(角色/门/时段) + 信任阈值 → OPEN/DENY
```

## 五、报告素材（docs/）

| 文件 | 说明 |
| --- | --- |
| docs/选题论证单与总体设计方案.md | 选题论证单、要完成的内容、第 2 章知识点映射表、第 3 章总体设计（3.1~3.5），可直接复制进报告模板 |
| docs/图3-1_网络拓扑图.png | 网络拓扑图（2560×1760 高分辨率，插入 Word 用），含图号与图题 |
| docs/图3-1_网络拓扑图.svg | 同一拓扑图的矢量源文件，可无损缩放/编辑 |
| docs/方案设计总览.html | 拓扑图＋模块表＋论证要点＋流程＋环境的可视化总览页，可截图留作过程性材料 |
| docs/运行截图清单.md | 图 5-1~5-4 的编号、对应用例与报告引用位置，以及截图复现方法 |
| screenshots/图5-1~图5-4_*.png | 4 张实测运行截图（自带图号、图题、图下说明），直接插入报告 |
| **docs/课程设计报告_四层联动物联网安全门禁系统（目录完善版）.docx** | **完整课程设计报告（最终交付，请用这一份）**：封面、三级目录（53 条，可跳转 TOC 域 `\o "1-3"`）、中英文摘要、第 1~6 章、参考文献 8 条、附录 A~D；13388 中文字符，内嵌 5 张编号图与 28 张表，页码从正文重起，Word 打开时按 `updateFields` 自动刷新精确页码 |
| docs/课程设计报告_四层联动物联网安全门禁系统.docx | 目录完善前的旧版（45 条、页码缓存全为 1）。该文件当前被 Word/预览占用无法覆盖，**提交时请以「目录完善版」为准**；关闭旧文档后可将其重命名替换 |
| docs/课程设计报告_全文.html | 报告排版母版（HTML→DOCX 转换源），目录已同步扩展为三级；浏览器可直接打开或打印，HTML 质量门禁 100 分 |
| docs/课程设计报告_全文.md | Markdown 全文备用稿，便于把内容复制进学校指定的 Word 模板（目录由 Word 版 TOC 域承载，故 md 不含静态目录） |

### 目录完善说明（`tests/enhance_toc.py`）

原目录只有 2 级、45 条，且 45 个 PAGEREF 页码缓存全为 `1`。完善后：

- 目录扩展为**三级 53 条**，补齐第 4 章 8 个三级小节（4.2.1~4.4.2），并修正 4.7 条目文字与正文一致（补「（M9）」）；
- TOC 域由 `\o "1-2"` 改为 `\o "1-3"`，三级条目缩进对齐；
- 按正文内容量估算写入页码缓存（1~29，不再全为 1），同时保留 `settings.xml` 的 `updateFields=1`——**用 Word/WPS 打开时会自动更新为精确页码**，也可 `Ctrl+A` → `F9` 手动刷新；
- 正文 8 个 `<h3>` 补齐锚点 id，目录条目均可点击跳转。

## 六、过程性文件清单

| 文件 | 说明 |
| --- | --- |
| logs/access_log.jsonl | 门禁审计日志（每次刷卡的逐层证据） |
| logs/test_report.json | 8 用例自动化测试报告 |
| logs/tls_probe.json | TLS 版本/加密套件/mTLS 负向测试取证 |
| logs/stdout_main.txt / stdout_tests.txt / stdout_tls_probe.txt | 三个脚本的真实运行输出（截图数据源，可逐行核对） |
| logs/visual_demo_log.jsonl | 可视化控制台的演示刷卡记录（独立文件，不混入上面的审计日志） |
| logs/gui_verify.json | PyQt5 桌面控制台无界面验收结果：8/8 PASS 与连续重放信任联动链 |
| logs/pyside6_verify.json | PySide6 桌面控制台无界面验收结果（Python 3.14 / PySide6 6.12.1，8/8 PASS） |
| logs/pyside6_db_verify.json | 接入远程 MySQL 后的完整验收：数据源状态、8/8 PASS、输入框自定义用户有效期内放行 / 过期由 L4 拦截、信任联动链 |
| data/wlw_local.db | 远程库不可达时的本地回退库（自动建表，结构与远程库一致） |
| docs/可视化控制台_放行态.png | 网页版合法放行的四层联动界面效果图 |
| docs/可视化控制台_联动拦截态.png | 网页版连续异常后信任值下降、合法卡被 L3 拦下的界面效果图 |
| docs/可视化控制台_PyQt5_放行态.png | PyQt5 桌面控制台合法放行界面（图 5-5 候选素材） |
| docs/可视化控制台_PyQt5_联动拦截态.png | PyQt5 桌面控制台 L3 检出篡改界面（图 5-6 候选素材，含 4 条真实日志） |
| docs/可视化控制台_PySide6_放行态.png | Apple 风格桌面控制台合法放行界面（1440×1040，输入框手动填卡号，图 5-7 候选素材） |
| docs/可视化控制台_PySide6_联动拦截态.png | Apple 风格桌面控制台 L3 检出篡改界面（1440×1040，图 5-8 候选素材，含 4 条真实日志） |
| docs/可视化控制台_PySide6_有效期拦截.png | 输入框手动输入过期卡号，L4 以「卡片已过有效期」拒绝（图 5-9 候选素材） |
| docs/可视化控制台_PySide6_用户与权限.png | 用户与权限管理页：左侧真实数据表、右侧输入框表单、绿色远程 MySQL 状态（图 5-10 候选素材） |
| certs/*.crt / *.key | 自签名 CA、服务端、客户端证书（含私钥，仅实验环境使用） |
| certs/gen_certs.sh | 证书生成脚本（可复现） |

## 七、合规声明

所有安全实验均在本机回环地址（127.0.0.1:8883）授权环境内完成，未对任何外部网络实施扫描、嗅探或攻击。用户卡片与权限数据存放在课程分配的远程 MySQL 库 `wlw`（YOUR_MYSQL_HOST:3306），仅做本应用的数据存取，凭据集中在 `db_config.py` 且未写入报告与截图。证书私钥仅用于课程设计演示，请勿用于生产环境。

## 八、四天工作日志（docs/工作日志/）

按资料库模板 `XXXXX题目-第一组-2026年11月30日工作日志.docx` 生成。**课程设计周期为 5 天（11-30 ~ 12-04，对应 PPT 五个阶段），本组 4 天完成（11-30 ~ 12-03）**：阶段 01+02 合并到第 1 天，阶段 03/04/05 各占一天；第 5 天 12-04 仅用于答辩与机动，不单独填日志。

| 文件 | 对应 PPT 阶段 | 阶段输出 |
| --- | --- | --- |
| `…第一组-2026年11月30日工作日志.docx` | **01 选题论证 + 02 方案设计** | 选题论证单 + 拓扑图 + 模块表 |
| `…第一组-2026年12月1日工作日志.docx` | 03 编码实现 | 可运行程序 |
| `…第一组-2026年12月2日工作日志.docx` | 04 测试验证 | 用例表 + 截图 |
| `…第一组-2026年12月3日工作日志.docx` | 05 报告与答辩准备 | 报告 + 答辩 PPT（4 天收口，提前 1 天） |

每份严格复刻模板字段：抬头信息表（组别/组长/组员/选题名称/记录日期/记录人，并附课程周期说明）、一、今日工作内容记录（完成事项/遇到的问题/解决方式与收获）、二、下一步工作计划（序号/事项/负责人/时间）、三、教师检查意见（签字栏）。`四天工作日志总览.html` 为 4 天同页可视化（含第 5 天答辩机动的虚化节点），`工作日志填报说明.md` 含命名规范、提交邮箱与待补填字段，`_src/` 保留 4 份 HTML 源文件。原 5 天 5 份版本（12-04 日志、`五天工作日志总览.html`）已删除。

**提交要点**：命名「设计名称+组名+日期工作日志」，每天 18:00 前由组长填报并发至 `lear22@163.com`；提交前请补填组别、组长、组员姓名、记录人，文件名中的组名 `第一组` 为模板示例占位，请按实际组名替换。

## 九、可视化控制台（visual_demo.py + web/index.html）

给「四层联动」补的直观演示入口，`python visual_demo.py` 后浏览器自动打开 `http://127.0.0.1:8080/`，按 `Ctrl+C` 结束。**零第三方依赖**，仍是纯标准库。

页面能做什么：

- **四层流水线逐层点亮**：点任一场景，L1→L2→L3→L4 依次由灰变绿或变红，每层显示本层真实字段，可展开「查看本层报文」看 JSON；
- **门的开合反馈**：OPEN 时门板旋开并泛绿光，DENY 时门框变红并抖动，下方给出 L4 的完整决策依据；
- **动态信任仪表**：显示 `before → after`、风险等级与 0.55 放行门槛刻度线，进度条低于门槛转红；
- **场景按钮**：TC01~TC08 直接复用 `tests/test_runner.py` 的用例表，与报告表 5-2 一一对应；另有自定义刷卡（选持卡人、门、重放/篡改/未靠近）；
- **联动演示**：一键「连续异常 3 次 → 再刷合法卡」，可现场看到信任值从 0.2857 降到 0.1538，之后合法卡因 `L3信任值0.2143低于门槛0.55` 被拒——这是四层闭环最直观的证据；
- **自动演示 8 个用例**、**重置会话**、**实时审计日志**。

数据真实性：页面所有字段来自 `main.AccessSystem.swipe()` 的真实返回值，仍经 `127.0.0.1:8883` 的 TLS 双向认证通道上送，由 L3/L4 实际计算，前端只做呈现。演示记录写入独立的 `logs/visual_demo_log.jsonl`，**不改动**课程设计的 `logs/access_log.jsonl`；`visual_demo.py` 未修改 `main.py`、`config.py` 及四层源码的任何逻辑。

答辩投屏建议：先点 TC01 讲正常放行，再点 TC05 讲 L3 检出篡改，最后点「联动演示」讲动态信任闭环，全程约 1 分钟。两张界面效果图见 `docs/可视化控制台_放行态.png` 与 `docs/可视化控制台_联动拦截态.png`。

## 十、PyQt5 桌面可视化控制台（desktop_gui.py）

网页版之外新增的**本地桌面窗口**，用 PyQt5 直接绘制，单进程运行，不启动 HTTP 服务、不打开浏览器；PyCharm 里直接 Run `desktop_gui.py` 即可（项目 SDK 3.14 已装 PyQt5 5.15.11）。

界面内容：

- 左侧：TC01~TC08 用例按钮（正常/越权/攻击按颜色区分）、自定义刷卡（持卡人、受控门、重放/篡改/卡片未靠近）、自动演示 8 用例、连续重放 3 次 + 合法卡复刷、重置会话；
- 中间：L1→L2→L3→L4 四张流水线卡片逐层点亮，每张显示该次真实报文字段；顶部给出 `TLSv1.3 / TLS_AES_256_GCM_SHA384 / mTLS 双向认证 / 127.0.0.1:8883`；下方是 L4 的完整判定依据；
- 右侧：门禁开合示意（OPEN 浅绿通道、DENY 红框闭锁）、最终决策大字、判定层级、动态信任仪表（before → after 与 0.55 门槛线）、HMAC 校验与篡改标记；
- 底部：实时联动日志表，逐条记录本次会话的每次真实刷卡。

数据仍然是真的：界面复用 `visual_demo.py` 的装配函数，底层调用 `main.AccessSystem.swipe()`，经 8883 端口真实 mTLS 通道上送，由 L3/L4 实际计算；演示记录写入独立的 `logs/visual_demo_log.jsonl`，不改动 `logs/access_log.jsonl`，也未修改 `main.py`、`config.py` 及四层源码。

命令行验收（不开窗口）：

```bash
python desktop_gui.py --list                       # 列出 TC01~TC08
python desktop_gui.py --verify > logs/gui_verify.json
```

`--verify` 实测：8/8 PASS，TLSv1.3 / TLS_AES_256_GCM_SHA384；连续重放链信任值 0.5000 → 0.2857 → 0.2000 → 0.1538，合法卡复刷时 0.2143 < 0.55 被 L3 拒绝。

答辩投屏截图（Windows 无桌面会话时离屏渲染，成品已存入 docs/）：

```bat
set QT_QPA_PLATFORM=offscreen:size=1600x1000
set QT_QPA_FONTDIR=C:/Windows/Fonts
python desktop_gui.py --pre TC02 --case TC01 --shot docs/可视化控制台_PyQt5_放行态.png
python desktop_gui.py --pre TC01,TC02,TC04 --case TC05 --shot docs/可视化控制台_PyQt5_联动拦截态.png
```

`--pre` 先真实跑几个用例让底部日志表带上历史，最后一条 `--case` 的结果即截图画面。两张图可作为第 5 章图 5-5 / 图 5-6 的候选素材，**当前没有改动最终报告 DOCX**（最终交付仍为「目录完善版」）。

## 十一、Apple 风格桌面控制台（desktop_pyside6.py，推荐答辩投屏）

用 PySide6 重做的界面，参考 Apple 官网的视觉语言：大量留白、细体大字、无边框自绘顶栏、圆角浅灰块与柔和渐变、蓝色胶囊按钮、平滑淡入与门开合动画。单进程运行，不启 HTTP 服务、不打开浏览器，PyCharm 里直接 Run `desktop_pyside6.py`。

- Hero：「安全，贯穿每一层。」+ 四层链路副标题 + **卡片 UID 输入框、门号输入框、攻击方式下拉、刷卡按钮**。快捷场景只负责把卡号回填进输入框，刷卡不再依赖预设模拟数据；
- 顶部：`联动演示 / 用户与权限` 导航 + 数据源状态胶囊（绿色「远程 MySQL wlw」或橙色「本地回退库」）；
- 左侧：渐变门禁产品图（OPEN 绿勾通道、DENY 红叉闭锁）、已放行 / 已拒绝大字、动态信任仪表（含 0.55 门槛刻线）；
- 右侧：四层浅灰卡片逐层淡入点亮，每张显示该次真实报文的两个关键字段与状态；「查看逐层报文」弹窗给出完整 JSON，便于答辩时逐项核对；
- 底部：TC01~TC08 快捷场景胶囊 + 自动演示 / 连续重放联动 / 重置会话 + 最近 5 条极简联动记录；
- 「用户与权限」页：用户卡片与角色权限两张真实数据表，右侧输入框表单可增删改查，字段含身份、可进门、允许时段、最低信任、有效期起止、状态与种子；保存后立即作用于四层判定。

数据仍然真实：复用 `visual_demo.py` 的装配函数，底层是 `main.AccessSystem.swipe()` 经 8883 端口真实 mTLS 通道上送，由 L3/L4 实际计算；卡库与策略从第十二节的统一数据层读取（远程 MySQL），界面保存后 L1/L4 每次判定都动态取最新值，无需重启。演示记录写入 `logs/visual_demo_log.jsonl`，不改动 `logs/access_log.jsonl`。

```bash
python desktop_pyside6.py --list
python desktop_pyside6.py --verify > logs/pyside6_db_verify.json
python desktop_pyside6.py --uid A1B2C3D4E5F60003 --door D01   # 手动输入刷卡
python desktop_pyside6.py --page manage                        # 直接打开用户与权限页
```

验收：3.13 与 3.14 下均 8/8 PASS、TLSv1.3、数据源 `mode=mysql`；连续重放链 0.5000 → 0.2857 → 0.2000 → 0.1538，合法卡复刷 0.2143 < 0.55 被 L3 拒绝；输入框自定义用户有效期内 OPEN、过期由 L4 以「卡片已过有效期」DENY。结果见 `logs/pyside6_db_verify.json`。

截图（Windows 无桌面会话时离屏渲染，1440×1040 成品已存 docs/）：

```bat
set QT_QPA_PLATFORM=offscreen:size=1600x1200
set QT_QPA_FONTDIR=C:/Windows/Fonts
python desktop_pyside6.py --pre TC02 --case TC01 --shot docs/可视化控制台_PySide6_放行态.png
python desktop_pyside6.py --pre TC01,TC02,TC04 --case TC05 --shot docs/可视化控制台_PySide6_联动拦截态.png
python desktop_pyside6.py --uid A1B2C3D4E5F60003 --shot docs/可视化控制台_PySide6_有效期拦截.png
python desktop_pyside6.py --page manage --shot docs/可视化控制台_PySide6_用户与权限.png
```

四张图可作为第 5 章图 5-7 ~ 图 5-10 候选素材，**未改动最终报告 DOCX**。三个演示入口（网页版 / PyQt5 / PySide6）共用同一套真实四层链路。

## 十二、远程 MySQL 数据存储与用户权限管理

### 12.1 连接配置

`db_config.py` 集中管理 `YOUR_MYSQL_HOST:3306` / 库 `wlw` / 账号 `wlw`，优先级为同名环境变量 > 文件默认值，可用 `WLW_DB_HOST`、`WLW_DB_PORT`、`WLW_DB_USER`、`WLW_DB_PASSWORD`、`WLW_DB_NAME` 覆盖。

实测服务端为 MySQL 5.7.44（utf8mb4），`wlw@%` 对 `wlw.*` 拥有全部权限，建表与读写均正常。早期从本机出口 IP 连接曾返回 `1130 Host ... is not allowed to connect`，现在白名单已放行；`root` 从外网登录仍被拒（1045），本应用不使用 root。凭据是课程环境明文口令，**只放在 `db_config.py`，未写入报告、日志与截图，请勿提交到公开仓库**。

### 12.2 表结构

| 表 | 主要字段 | 用途 |
| --- | --- | --- |
| `cards` | `uid`(PK)、`owner`、`role`、`seed`、`status`、`valid_from`、`valid_until`、`doors`、`hour_start`、`hour_end`、`min_trust`、`updated_at` | 用户卡片：身份、有效期、卡片级权限覆盖、状态与注销 |
| `policies` | `role`(PK)、`doors`、`allow_start`、`allow_end`、`min_trust`、`updated_at` | 角色默认权限：可进门、允许时段、最低信任门槛 |
| `access_logs` | `id`(PK)、`ts`、`uid`、`door_id`、`decision`、`trust_after`、`blocked_by`、`reason`、`source` | 每次真实刷卡的决策结果（`course` 课程运行 / `demo` 演示） |

`doors` 以 JSON 数组文本存储；有效期用 `YYYY-MM-DD` 字符串，比较按字典序即可；卡片级 `doors` / `hour_start` / `hour_end` / `min_trust` 留空时自动跟随角色策略。

### 12.3 数据链路

1. 启动时 `repository.init()` 连远程库并自动建表；空库时用原有 `data/cards.json`、`data/policies.json` 导入 5 张卡与 4 条策略，**保证 TC01~TC08 结果不变**；
2. 全量数据载入内存缓存，写操作「写库 + 更新缓存」，界面保存后 L1 的 `load_cards()` 与 L4 的 `load_policies()` 每次动态取最新值，无需重启；
3. L4 在原有 RBAC 之前新增两步：卡片有效期校验、卡片级权限覆盖；所有新拒绝理由以 `L4授权失败` 开头，仍能正确归类到 L4；
4. `main.py` 每次刷卡在写 JSONL 审计日志的同时写入 `access_logs` 表，数据库异常被静默吞掉，绝不影响门禁判定；
5. 远程库不可达时自动回退 `data/wlw_local.db`，界面顶部显示橙色「本地回退库」；管理页「重连远程库」会重新连 MySQL 并把回退期间的数据全量回迁，不丢数据。启动时会自愈重连一次，MySQL 单次操作失败也会自动重试一次再降级。

### 12.4 界面里怎么设置

打开 `python desktop_pyside6.py` → 顶部点「用户与权限」→ 左侧表格点任意一行带到右侧表单，改完点「保存」即写入远程库：

- **身份**：`身份` 下拉，可编辑；角色默认权限在「角色权限」页改；
- **对应权限**：`可进门`（逗号分隔，如 `D01,D02`）、`允许时段`（如 `7,22`）、`最低信任`（如 `0.55`），留空则跟随角色默认值；
- **有效期**：`生效日期` / `到期日期` 两个日期输入框，过期或尚未生效的卡由 L4 直接拒绝；
- **状态**：正常 / 注销；`种子 seed` 为 L1 挑战应答密钥，可点「随机」生成。

回到「联动演示」，在输入框手动填卡号与门号点「刷卡」，走的仍是 L1→L2→L3→L4 真实链路，只是数据来自数据库而不是预设 JSON。

### 12.5 验收结果

`logs/pyside6_db_verify.json`（Python 3.13 与 3.14 各跑一次）：数据源 `mode=mysql`、8/8 PASS、`manual_input_ok=true`；连续重放链 0.5000 → 0.2857 → 0.2000 → 0.1538。远程库最终为 5 张卡、4 条策略、41 条真实审计记录。有效期与权限覆盖实测：有效期内自定义 UID 放行、改成 2021-01-01 到期后 L4 拒绝、卡片级只授权 D02 时刷 D01 被拒刷 D02 放行。
