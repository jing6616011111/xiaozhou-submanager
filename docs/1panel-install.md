# 1Panel 安装详细教程

本文说明如何通过 1Panel 部署“小周订阅管理”。

## 方式一：1Panel 应用商店外部编排

### 1. 准备目录

SSH 登录服务器：

```bash
mkdir -p /opt/xiaozhou-submanager
cd /opt/xiaozhou-submanager
```

下载代码：

```bash
git clone https://github.com/jing6616011111/xiaozhou-submanager.git app
cd app
cp .env.example .env
```

编辑 `.env`：

```bash
nano .env
```

示例：

```env
SUBMANAGER_ADMIN_PASSWORD=你的管理密码
SUBMANAGER_SECRET_KEY=请换成随机长字符串
SUBMANAGER_PUBLIC_BASE_URL=https://key.example.com
SUBMANAGER_PORT=8819
SUBMANAGER_SECURE_COOKIE=true
```

生成随机密钥：

```bash
openssl rand -base64 48
```

### 2. 在 1Panel 创建编排

1. 登录 1Panel。
2. 进入 `容器` -> `编排`。
3. 点击 `创建编排`。
4. 名称填写：`xiaozhou-submanager`。
5. 路径选择：`/opt/xiaozhou-submanager/app`。
6. Compose 文件选择：`docker-compose.yml`。
7. 点击确认并启动。

启动后检查容器状态：

```bash
docker compose ps
```

### 3. 端口访问

如果没有配置域名反代，可以直接访问：

```text
http://服务器IP:8819
```

注意：使用 HTTP/IP 直连时，`.env` 应该设置：

```env
SUBMANAGER_SECURE_COOKIE=false
SUBMANAGER_PUBLIC_BASE_URL=http://服务器IP:8819
```

### 4. 配置网站反向代理

如果你要使用域名，例如：

```text
key.example.com
```

在 1Panel 中：

1. 进入 `网站`。
2. 点击 `创建网站`。
3. 类型选择 `反向代理`。
4. 主域名填写：`key.example.com`。
5. 代理地址填写：

```text
http://127.0.0.1:8819
```

6. 保存。

### 5. 配置 HTTPS

1. 进入刚创建的网站。
2. 打开 `HTTPS`。
3. 选择 `Let's Encrypt`。
4. 申请证书。
5. 开启强制 HTTPS。

HTTPS 开启后，确认 `.env`：

```env
SUBMANAGER_PUBLIC_BASE_URL=https://key.example.com
SUBMANAGER_SECURE_COOKIE=true
```

修改 `.env` 后重启编排：

```bash
cd /opt/xiaozhou-submanager/app
docker compose restart
```

## 方式二：用一键脚本安装，再用 1Panel 管理反代

执行：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh \
  | DOMAIN=key.example.com ADMIN_PASSWORD='你的管理密码' bash
```

然后在 1Panel 创建反向代理网站：

```text
域名：key.example.com
代理地址：http://127.0.0.1:8819
```

这种方式最简单，1Panel 只负责域名和 HTTPS。

## 更新

SSH 执行：

```bash
cd /opt/xiaozhou-submanager/app
git pull
docker compose up -d --build
```

如果 1Panel 编排界面支持重新构建，也可以在界面中点击重新构建。

## 常见问题

### 登录后又跳回登录页

检查：

```env
SUBMANAGER_SECURE_COOKIE=true
```

如果你是 HTTP 访问，改成：

```env
SUBMANAGER_SECURE_COOKIE=false
```

如果你是 HTTPS 访问，保持：

```env
SUBMANAGER_SECURE_COOKIE=true
```

### 订阅链接里显示 IP 而不是域名

修改：

```env
SUBMANAGER_PUBLIC_BASE_URL=https://你的域名
```

然后重启：

```bash
docker compose restart
```

### 端口被占用

修改 `.env`：

```env
SUBMANAGER_PORT=18819
```

然后反向代理到：

```text
http://127.0.0.1:18819
```
