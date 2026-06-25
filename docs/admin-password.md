# 管理密码设置教程

## 一键安装时设置密码

推荐安装时直接指定管理密码：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh \
  | ADMIN_PASSWORD='你的强密码' bash
```

同时指定域名：

```bash
curl -fsSL https://raw.githubusercontent.com/jing6616011111/xiaozhou-submanager/main/install.sh \
  | DOMAIN=key.example.com ADMIN_PASSWORD='你的强密码' bash
```

## 查看当前密码

一键安装未指定 `ADMIN_PASSWORD` 时，会自动生成初始管理密码。安装结束会直接显示密码，同时也会保存到：

```bash
cat /opt/xiaozhou-submanager/admin-password.txt
```

如果你后续手动改过 `.env`，以 `.env` 里的值为准：

```bash
grep '^SUBMANAGER_ADMIN_PASSWORD=' /opt/xiaozhou-submanager/app/.env
```

## 修改管理密码

编辑配置文件：

```bash
nano /opt/xiaozhou-submanager/app/.env
```

修改这一行：

```env
SUBMANAGER_ADMIN_PASSWORD=新的管理密码
```

重启容器：

```bash
cd /opt/xiaozhou-submanager/app
docker compose restart
```

同步密码备份文件：

```bash
printf '%s\n' '新的管理密码' > /opt/xiaozhou-submanager/admin-password.txt
chmod 600 /opt/xiaozhou-submanager/admin-password.txt
```

## 1Panel 中修改密码

1. 打开 1Panel。
2. 进入 `容器` -> `编排`。
3. 找到 `xiaozhou-submanager`。
4. 编辑 `.env` 或编排环境变量。
5. 修改 `SUBMANAGER_ADMIN_PASSWORD`。
6. 重新构建或重启编排。

## 密码建议

不要使用服务器 root 密码作为后台密码。建议：

```text
长度至少 16 位
包含大小写字母、数字、符号
不要和 SSH、数据库、1Panel 密码相同
```

如果订阅链接泄露，请登录后台点击“重置链接”，这会让旧订阅 URL 失效。
