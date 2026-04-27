# Stock Platform

一个基于 FastAPI 的美股分析与跟踪平台，包含仪表盘、个股详情、组合管理、信号、提醒和定时同步能力。

## License

This repository is proprietary source code.

- No open source license is granted.
- Access is limited to authorized private evaluation only.
- Redistribution, public posting, commercial use, and derivative works are prohibited without prior written permission from the owner.

See `LICENSE` for the full terms.

## 本地运行

1. 创建虚拟环境并安装依赖

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

2. 复制环境变量模板

```bash
cp .env.example .env
```

3. 按需填写 `.env`

- `POLYGON_API_KEY`：如需使用 Polygon / Massive 数据，必须配置
- `FINNHUB_API_KEY`：如需使用 Finnhub 数据，必须配置
- `TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID`：如需启用 Telegram 通知，必须配置
- `DATABASE_URL`：可选。不填时默认使用本地 SQLite

4. 启动服务

```bash
uvicorn app.main:app --reload
```

默认访问地址：`http://127.0.0.1:8000`

## `.env` 和数据库说明

以下文件不会提交到 GitHub：

- `.env`
- `data/platform.db`

原因：

- `.env` 通常包含 API Key、数据库连接串、机器人令牌等敏感信息
- `data/platform.db` 是本地运行时数据库，不适合作为源码仓库的一部分

首次运行时，应用会自动创建数据库表。

默认数据库位置：

```text
data/platform.db
```

如果你希望使用 PostgreSQL，例如部署到 Railway，可以在 `.env` 中配置：

```env
DATABASE_URL=postgresql://user:pass@host:5432/dbname
```

应用启动时会自动转换为 `asyncpg` 连接格式。

## 已提供的示例配置

仓库中保留了：

- `.env.example`：环境变量模板
- `data/.gitkeep`：保留空目录，确保数据库目录存在

拉取仓库后的典型准备步骤：

```bash
cp .env.example .env
mkdir -p data
```

## 部署

仓库包含：

- `Procfile`
- `railway.json`

可直接用于 Railway 一类的平台部署。
