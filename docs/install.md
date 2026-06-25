# 安装环境配置

本文档说明如何把“小周订阅管理”部署到 Linux 服务器。

## 服务器要求

推荐环境：

```text
系统：Debian 11+ / Ubuntu 20.04+ / CentOS 8+ / AlmaLinux / Rocky Linux
内存：512 MB+
磁盘：1 GB+
网络：可以访问 GitHub 和 Docker 镜像源
权限：root 用户
```

需要的软件：

```text
Docker
Docker Compose v2
curl
openssl
tar
```

一键安装脚本会自动尝试安装 Docker。

## 一键安装

默认安装：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh | bash
```

指定域名：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh \
  | DOMAIN=key.example.com bash
```

指定端口：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh \
  | PORT=18819 bash
```

指定管理密码：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh \
  | ADMIN_PASSWORD='你的强密码' bash
```

同时指定域名、端口、密码：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh \
  | DOMAIN=key.example.com PORT=8819 ADMIN_PASSWORD='你的强密码' bash
```

如果你要先下载脚本再执行，也可以：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh -o install.sh
bash install.sh
```

## 环境变量

`.env` 示例：

```env
SUBMANAGER_ADMIN_PASSWORD=你的管理密码
SUBMANAGER_SECRET_KEY=随机长字符串
SUBMANAGER_PUBLIC_BASE_URL=https://key.example.com
SUBMANAGER_PORT=8819
SUBMANAGER_SECURE_COOKIE=true
```

说明：

| 变量 | 说明 |
| --- | --- |
| `SUBMANAGER_ADMIN_PASSWORD` | 管理后台登录密码 |
| `SUBMANAGER_SECRET_KEY` | 登录 Cookie 签名密钥，必须保密 |
| `SUBMANAGER_PUBLIC_BASE_URL` | 后台显示和客户端使用的外部访问地址 |
| `SUBMANAGER_PORT` | Docker 映射到宿主机的端口 |
| `SUBMANAGER_SECURE_COOKIE` | 使用 HTTPS 时填 `true`，仅 HTTP 访问时填 `false` |

## 手动 Docker Compose 安装

```bash
git clone https://github.com/jing6616011111/xiaozhou-submanager.git
cd xiaozhou-submanager
cp .env.example .env
nano .env
docker compose up -d --build
```

访问：

```text
http://服务器IP:8819
```

如果你用了域名和反向代理，访问：

```text
https://你的域名
```

## 编译 Docker 安装包

在源码目录执行：

```bash
bash scripts/build-release-package.sh
```

生成文件：

```text
dist/xiaozhou-submanager-版本号.tar.gz
```

把压缩包上传到服务器后：

```bash
tar -xzf xiaozhou-submanager-版本号.tar.gz
cd xiaozhou-submanager-版本号
cp .env.example .env
nano .env
docker compose up -d --build
```

## 更新

一键安装目录默认是：

```bash
cd /opt/xiaozhou-submanager/app
```

更新代码：

```bash
git pull
docker compose up -d --build
```

如果不是 git clone 安装，可以重新执行一键安装脚本。已有数据库在 `data/` 目录，默认不会被 Docker 删除。

重复执行一键安装脚本时，脚本会保留已有：

```text
.env
data/
```

如果你明确想重新生成 `.env`，可以执行：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh \
  | RESET_ENV=true DOMAIN=key.example.com ADMIN_PASSWORD='新的管理密码' bash
```

## 重启

```bash
cd /opt/xiaozhou-submanager/app
docker compose restart
```

## 查看日志

```bash
cd /opt/xiaozhou-submanager/app
docker compose logs -f
```

## 备份

备份 SQLite 数据库和环境文件：

```bash
cd /opt/xiaozhou-submanager/app
tar -czf submanager-backup-$(date +%F).tar.gz data .env
```

恢复时把 `data/` 和 `.env` 放回应用目录，然后重启：

```bash
docker compose restart
```

## 卸载

```bash
cd /opt/xiaozhou-submanager/app
docker compose down
cd /
rm -rf /opt/xiaozhou-submanager
```

如果你只想停止容器，不删除数据：

```bash
cd /opt/xiaozhou-submanager/app
docker compose down
```
