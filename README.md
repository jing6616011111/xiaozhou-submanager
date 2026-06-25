# 小周订阅管理

一个轻量的代理节点订阅管理后台，支持添加节点、生成订阅链接、复制订阅地址，并兼容 Shadowrocket 和 v2rayN。

## 功能

- 网页后台登录
- 添加 `ss://`、`vmess://`、`vless://`、`trojan://` 节点
- 自动生成 Base64 订阅链接
- 一键复制订阅链接
- 重置订阅链接
- SQLite 本地存储
- Docker / Docker Compose 部署
- 一键安装脚本
- 1Panel 部署教程

## 一键安装

服务器上直接执行：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh | bash
```

自定义域名、端口和密码：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh \
  | DOMAIN=key.xiaozhouyi.cn PORT=8819 ADMIN_PASSWORD='你的强密码' bash
```

## Docker Compose 手动安装

```bash
git clone https://github.com/jing6616011111/xiaozhou-submanager.git
cd xiaozhou-submanager
cp .env.example .env
```

编辑 `.env`：
文件路径：`ls -la /opt/xiaozhou-submanager/app`
```env
SUBMANAGER_ADMIN_PASSWORD=你的管理密码
SUBMANAGER_SECRET_KEY=随机长密钥
SUBMANAGER_PUBLIC_BASE_URL=https://你的域名
SUBMANAGER_PORT=8819
SUBMANAGER_SECURE_COOKIE=true
```

启动：

```bash
docker compose up -d --build
```

## 编译发布包

在本地或服务器源码目录执行：

```bash
bash scripts/build-release-package.sh
```

生成文件：

```text
dist/xiaozhou-submanager-版本号.tar.gz
```

## 常用文档

- [安装环境配置](docs/install.md)
- [管理密码设置教程](docs/admin-password.md)
- [1Panel 安装详细教程](docs/1panel-install.md)

## 目录说明

Docker Compose 默认数据目录：

```text
data/app.sqlite3
```

一键安装默认目录：

```text
/opt/xiaozhou-submanager/app
/opt/xiaozhou-submanager/app/.env
/opt/xiaozhou-submanager/app/data
/opt/xiaozhou-submanager/admin-password.txt
```

## 客户端使用

登录后台后复制订阅链接，导入：

- Shadowrocket：`首页 +` -> `Subscribe / 订阅`
- v2rayN：`订阅分组` -> `订阅分组设置` -> `添加`

如果订阅链接泄露，别人就能使用你的节点。发现泄露后请立刻点击后台里的“重置链接”。
