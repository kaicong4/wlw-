# 四层联动物联网安全门禁系统

《物联网信息安全技术》课程设计 · 基于四层联动的物联网安全门禁系统设计与实现（L1 → L2 → L3 → L4 全层联动）。

本项目是**可运行的主程序**：一个 PySide6 桌面控制台，加一条真实的四层安全链路。一次刷卡会依次经过感知接入、安全传输、分析评估、授权决策，界面上逐层点亮的就是各层真实返回值，不是预设动画。

## 一、功能

- **L1 感知接入**：RFID 采集、曼彻斯特编码、HMAC-SHA256 挑战应答、nonce 防重放。
- **L2 安全传输**：TLS 1.3 双向认证（mTLS）、MQTT 主题封装、报文 HMAC、4 字节长度帧。
- **L3 分析评估**：SHA-256 摘要、完整性校验、Beta 分布动态信任、风险分级。
- **L4 授权决策**：客户端证书身份、RBAC 角色/门/时段、**卡片有效期**、信任阈值联动。
- **桌面控制台**：卡片 UID 与门号手动输入、攻击方式切换、TC01~TC08 快捷场景、连续重放联动演示、四层卡片逐层点亮、门开合、信任仪表、逐层报文详情、实时联动日志。
- **用户与权限管理**：增删改查卡片与角色策略，可设置身份、可进门、允许时段、最低信任、有效期起止、状态、seed，保存后立即作用于四层判定。
- **数据存储**：远程 MySQL（cards / policies / access_logs 三张表），不可达时自动回退本地 SQLite，界面显式标注当前数据源。
- **全屏与缩放**：整体等比放大缩小，适合答辩投屏。

## 二、环境与依赖

- Python 3.8+（已在 3.13 / 3.14 实测）。
- `pip install PySide6==6.12.1 pymysql==1.1.1`
  - 四层核心仅用标准库；PySide6 是界面依赖；pymysql 是远程库驱动。
  - pymysql 缺失或远程库不可达时，`repository.py` 自动回退到标准库 sqlite3，功能不受影响。
- openssl：仅重新生成自签名证书时需要。

## 三、快速开始

```bash
# 1. 配置数据库（db_config.py 已被 .gitignore 排除，不会被提交）
cp db_config.example.py db_config.py
#    编辑 db_config.py，填入课程分配的 MySQL 地址/库/账号/口令
#    也可用环境变量：WLW_DB_HOST / WLW_DB_PORT / WLW_DB_USER / WLW_DB_PASSWORD / WLW_DB_NAME

# 2. 首次运行前生成 mTLS 证书（私钥同样被 .gitignore 排除）
bash certs/gen_certs.sh

# 3. 启动桌面控制台
python desktop_pyside6.py
```

PyCharm 里直接打开本目录、运行 `desktop_pyside6.py` 即可。程序启动时会连数据库并自动建表，空库时用 `data/cards.json`、`data/policies.json` 导入 5 张卡和 4 条策略作为种子。

## 四、界面操作

| 操作 | 方式 |
| --- | --- |
| 手动刷卡 | 主界面输入卡片 UID、门号，选择攻击方式，点「刷卡」或回车 |
| 快捷场景 | 底部 TC01~TC08 胶囊按钮，点击后自动回填输入框并执行 |
| 连续重放联动 | 「连续重放联动」按钮，演示信任值下降后合法卡被 L3 拒绝 |
| 用户与权限 | 顶部「用户与权限」导航，左侧表格选人、右侧表单改完点保存 |
| 放大 / 缩小 | 顶栏 `−` / `+`，或 `Ctrl++` / `Ctrl+-` / `Ctrl+滚轮`，范围 80%~160% |
| 恢复 100% | 顶栏百分比按钮，或 `Ctrl+0` |
| 全屏 | 顶栏「全屏」或 `F11`，`Esc` 退出 |

缩放使用 Qt 原生高 DPI 因子，字体、控件几何、门禁自绘图整体等比变化。改变倍数时会**重启一次进程**并自动恢复输入框内容、当前页面和联动日志，因此界面不会错位、交互不受影响。全屏状态下调整缩放也会自动回到全屏。

## 五、项目结构

| 文件 | 作用 |
| --- | --- |
| `desktop_pyside6.py` | 主程序：Apple 风格桌面控制台，含全屏与缩放 |
| `visual_demo.py` | 桌面控制台的四层数据装配层（主程序运行时依赖） |
| `main.py` | 四层链路编排 `AccessSystem.swipe()`，命令行可跑五场景 demo |
| `config.py` / `common.py` | 全局配置、报文数据结构 |
| `l1_perception.py` | L1 感知接入 |
| `l2_transport.py` | L2 TLS/mTLS 服务端与客户端 |
| `l3_analysis.py` | L3 完整性校验与动态信任 |
| `l4_decision.py` | L4 RBAC、有效期与信任阈值决策 |
| `repository.py` | 统一数据访问层：MySQL 优先、SQLite 回退、缓存与审计入库 |
| `db_config.example.py` | 数据库配置模板（脱敏，复制为 `db_config.py` 后填写） |
| `data/cards.json` / `data/policies.json` | 空库初始化用的种子数据 |
| `certs/` | 公钥证书与 `gen_certs.sh`；私钥 `*.key` 不入库 |
| `.gitignore` | 排除凭据、私钥与本地运行时产物 |

## 六、数据库表

| 表 | 主要字段 |
| --- | --- |
| `cards` | uid, owner, role, seed, status, valid_from, valid_until, doors, hour_start, hour_end, min_trust |
| `policies` | role, doors, allow_start, allow_end, min_trust |
| `access_logs` | ts, uid, door_id, decision, trust_after, blocked_by, reason, source |

卡片级 `doors` / 时段 / `min_trust` 留空时跟随角色策略；有效期由 L4 判定，过期卡以「卡片已过有效期」拒绝。`main.py` 每次刷卡结果同步写入 `access_logs`。

## 七、验收

```bash
python desktop_pyside6.py --list          # 列出 TC01~TC08
python desktop_pyside6.py --verify        # 无界面实跑 8 用例 + 信任联动链
```

实测结果：8/8 PASS，TLSv1.3 / TLS_AES_256_GCM_SHA384 / mTLS；连续重放链信任值 0.5000 → 0.2857 → 0.2000 → 0.1538，合法卡复刷 0.2143 < 0.55 被 L3 拒绝。

离屏取证（Windows 无桌面会话时）：

```bat
set QT_QPA_PLATFORM=offscreen:size=1900x1400
set QT_QPA_FONTDIR=C:/Windows/Fonts
python desktop_pyside6.py --pre TC02 --case TC01 --shot logs/open.png
python desktop_pyside6.py --page manage --shot logs/manage.png
```

## 八、安全说明

- 本仓库为公开仓库，**明文数据库口令与 TLS 私钥一律不提交**：`db_config.py`、`certs/*.key` 已由 `.gitignore` 排除，只提供 `db_config.example.py` 模板。
- clone 本仓库后需按第三节自行填写 `db_config.py` 并运行 `gen_certs.sh` 生成证书，才能直连远程库；否则程序自动回退到本地 SQLite，界面会显示「本地回退库」。
- 所有安全实验均在本机回环地址 `127.0.0.1:8883` 的授权环境内完成；自签名证书仅用于课程演示，请勿用于生产环境。

> 课程设计报告、工作日志、拓扑图、实测截图以及早期的网页版 / PyQt5 版演示程序不在本精简版中。完整工程已存档在仓库首个提交（`57171f2`）的 git 历史里，需要时可用 `git checkout 57171f2 -- docs/` 取回。
