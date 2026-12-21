# Stock Platform

一个基于 FastAPI 的美股分析与跟踪平台，包含仪表盘、投资原则核对、个股详情、组合管理、信号、提醒和定时同步能力。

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

- 行情数据默认使用 Yahoo Finance
- `LARK_WEBHOOK_URL`：可选。配置飞书/Lark 自定义机器人 Webhook 后，价格预警会推送到 Lark
- `LARK_WEBHOOK_SECRET`：可选。若机器人开启了签名校验，填写对应密钥
- `DATABASE_URL`：可选。不填时默认使用本地 SQLite

未配置 Lark 时，应用会照常启动，预警仍保存在页面中，推送会被静默跳过。

4. 启动服务

```bash
uvicorn app.main:app --reload
```

默认访问地址：`http://127.0.0.1:8000`

运行测试：

```bash
pip install -r requirements-dev.txt
python -m pytest -q
```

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

## 页面性能与缓存

个股详情页不再在请求中等待慢速基本面接口。页面先使用数据库中的日线和
`stock_enrichments` 缓存，基本面与 Beta 数据由后台任务补齐。

可用环境变量：

- `STOCK_ENRICHMENT_TTL_SECONDS`：基本面与 Beta 缓存有效期，默认 6 小时
- `STOCK_ENRICHMENT_YFINANCE_TIMEOUT_SECONDS`：yfinance 后台抓取超时，默认 45 秒
- `QUOTE_REQUEST_TIMEOUT_SECONDS`：单次报价请求超时，默认 6 秒
- `QUOTE_BATCH_CONCURRENCY`：组合报价并发数，默认 6
- `QUOTE_BATCH_TIMEOUT_SECONDS`：组合报价批次总超时，默认 6 秒
- `BETA_BATCH_TIMEOUT_SECONDS`：市场研判 Beta 计算总超时，默认 15 秒
- `BETA_BATCH_CONCURRENCY`：Beta 行情并发数，默认 6

外部 HTTP 请求复用同一个连接池。首次访问个股页会立即返回已保存数据，
后台更新完成后页面会重新加载缓存结果。

## 已提供的示例配置

仓库中保留了：

- `.env.example`：环境变量模板
- `data/.gitkeep`：保留空目录，确保数据库目录存在

拉取仓库后的典型准备步骤：

```bash
cp .env.example .env
mkdir -p data
```

## Lark 推送

在飞书或 Lark 群中添加自定义机器人，复制 Webhook 地址：

```env
LARK_WEBHOOK_URL=https://open.feishu.cn/open-apis/bot/v2/hook/xxxxxxxx
LARK_WEBHOOK_SECRET=
```

国际版 Lark 也可使用 `https://open.larksuite.com/open-apis/bot/v2/hook/...`。
如果机器人启用了签名校验，再填写 `LARK_WEBHOOK_SECRET`。

预警页提供「测试Lark」按钮。未配置 Webhook 时，该接口返回跳过状态，不会报错。

## 部署

仓库包含：

- `Procfile`
- `railway.json`
- `cursor-app.json`（发布时声明 Postgres）

可直接用于 Railway 一类的平台部署。发布到托管环境时，磁盘上的 SQLite 不会持久保存，因此需要使用平台提供的 Postgres。
