# -*- coding: utf-8 -*-
"""
db_config.example.py —— 数据库连接配置模板（脱敏）

使用方法：
    1. 复制本文件为同目录下的 db_config.py
       cp db_config.example.py db_config.py
    2. 把下面 YOUR_* 占位符改成课程分配的真实凭据，或改用环境变量：
       WLW_DB_HOST / WLW_DB_PORT / WLW_DB_USER / WLW_DB_PASSWORD / WLW_DB_NAME
    3. db_config.py 已被 .gitignore 排除，不会被提交到仓库。

优先级：同名环境变量 > db_config.py 中的默认值。
远程库不可达时 repository.py 会自动回退到本地 SQLite，功能不受影响。
"""
import os

MYSQL_HOST = os.environ.get("WLW_DB_HOST", "YOUR_MYSQL_HOST")
MYSQL_PORT = int(os.environ.get("WLW_DB_PORT", "3306"))
MYSQL_USER = os.environ.get("WLW_DB_USER", "YOUR_MYSQL_USER")
MYSQL_PASSWORD = os.environ.get("WLW_DB_PASSWORD", "YOUR_MYSQL_PASSWORD")
MYSQL_DATABASE = os.environ.get("WLW_DB_NAME", "YOUR_MYSQL_DATABASE")
MYSQL_CHARSET = "utf8mb4"

# 连接与读写超时（秒）：远程库不可达时不要让界面长时间卡住
CONNECT_TIMEOUT = 4
READ_TIMEOUT = 6
WRITE_TIMEOUT = 6
