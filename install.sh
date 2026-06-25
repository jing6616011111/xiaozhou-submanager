#!/usr/bin/env bash
set -Eeuo pipefail

APP_NAME="小周订阅管理"
DEFAULT_REPO_URL="https://github.com/jing6616011111/xiaozhou-submanager"
DEFAULT_BRANCH="main"

INSTALL_DIR="${INSTALL_DIR:-/opt/xiaozhou-submanager}"
REPO_URL="${REPO_URL:-$DEFAULT_REPO_URL}"
BRANCH="${BRANCH:-$DEFAULT_BRANCH}"
PORT="${PORT:-8819}"
DOMAIN="${DOMAIN:-}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-}"
RESET_ENV="${RESET_ENV:-false}"

log() {
  printf '\033[1;34m[INFO]\033[0m %s\n' "$*"
}

die() {
  printf '\033[1;31m[ERROR]\033[0m %s\n' "$*" >&2
  exit 1
}

require_root() {
  if [ "$(id -u)" -ne 0 ]; then
    die "请使用 root 用户运行，或执行：sudo bash install.sh"
  fi
}

detect_package_manager() {
  if command -v apt-get >/dev/null 2>&1; then
    echo "apt"
  elif command -v dnf >/dev/null 2>&1; then
    echo "dnf"
  elif command -v yum >/dev/null 2>&1; then
    echo "yum"
  else
    echo "unknown"
  fi
}

install_base_tools() {
  local pm
  pm="$(detect_package_manager)"
  case "$pm" in
    apt)
      apt-get update
      apt-get install -y ca-certificates curl tar openssl
      ;;
    dnf)
      dnf install -y ca-certificates curl tar openssl
      ;;
    yum)
      yum install -y ca-certificates curl tar openssl
      ;;
    *)
      command -v curl >/dev/null 2>&1 || die "未找到 curl，请先安装 curl"
      command -v tar >/dev/null 2>&1 || die "未找到 tar，请先安装 tar"
      ;;
  esac
}

install_docker_if_needed() {
  if command -v docker >/dev/null 2>&1; then
    log "Docker 已安装"
  else
    log "正在安装 Docker"
    curl -fsSL https://get.docker.com | sh
  fi

  systemctl enable --now docker >/dev/null 2>&1 || true

  if ! docker compose version >/dev/null 2>&1; then
    die "Docker Compose 插件不可用。请安装 Docker Compose v2 后重试。"
  fi
}

generate_secret() {
  command -v openssl >/dev/null 2>&1 || die "未找到 openssl，请先安装 openssl"
  openssl rand -base64 48 | tr -d '\n'
}

detect_public_base_url() {
  if [ -n "$DOMAIN" ]; then
    case "$DOMAIN" in
      http://*|https://*) printf '%s' "$DOMAIN" ;;
      *) printf 'https://%s' "$DOMAIN" ;;
    esac
    return
  fi

  local public_ip
  public_ip="$(curl -fsS --max-time 5 https://api.ipify.org 2>/dev/null || hostname -I | awk '{print $1}')"
  [ -n "$public_ip" ] || die "无法自动识别公网 IP，请使用 DOMAIN=你的域名 或 DOMAIN=http://服务器IP:$PORT 指定访问地址"
  printf 'http://%s:%s' "$public_ip" "$PORT"
}

download_source() {
  local tmpdir archive_url source_dir backup_dir
  tmpdir="$(mktemp -d)"
  backup_dir="$(mktemp -d)"
  archive_url="${REPO_URL%.git}/archive/refs/heads/${BRANCH}.tar.gz"

  if [ -d "$INSTALL_DIR/app/data" ]; then
    cp -a "$INSTALL_DIR/app/data" "$backup_dir/data"
  fi
  if [ -f "$INSTALL_DIR/app/.env" ]; then
    cp -a "$INSTALL_DIR/app/.env" "$backup_dir/.env"
  fi

  log "下载源码：$archive_url"
  curl -fL "$archive_url" -o "$tmpdir/source.tar.gz"
  tar -xzf "$tmpdir/source.tar.gz" -C "$tmpdir"
  source_dir="$(find "$tmpdir" -mindepth 1 -maxdepth 1 -type d | head -n 1)"
  [ -n "$source_dir" ] || die "源码解压失败"

  mkdir -p "$INSTALL_DIR"
  rm -rf "$INSTALL_DIR/app"
  mkdir -p "$INSTALL_DIR/app"
  cp -a "$source_dir"/. "$INSTALL_DIR/app/"
  if [ -d "$backup_dir/data" ]; then
    rm -rf "$INSTALL_DIR/app/data"
    cp -a "$backup_dir/data" "$INSTALL_DIR/app/data"
  fi
  if [ -f "$backup_dir/.env" ]; then
    cp -a "$backup_dir/.env" "$INSTALL_DIR/app/.env"
  fi
  rm -rf "$tmpdir"
  rm -rf "$backup_dir"
}

write_env_file() {
  local base_url secret secure_cookie password
  if [ -f "$INSTALL_DIR/app/.env" ] && [ "$RESET_ENV" != "true" ]; then
    log "检测到已有 .env，保留现有配置。如需重建配置，请设置 RESET_ENV=true"
    password="$(grep '^SUBMANAGER_ADMIN_PASSWORD=' "$INSTALL_DIR/app/.env" | cut -d= -f2- || true)"
    if [ -n "$password" ]; then
      printf '%s\n' "$password" > "$INSTALL_DIR/admin-password.txt"
      chmod 600 "$INSTALL_DIR/admin-password.txt"
    fi
    return
  fi

  base_url="$(detect_public_base_url)"
  secret="$(generate_secret)"
  password="$ADMIN_PASSWORD"

  if [ -z "$password" ]; then
    password="$(generate_secret)"
    password="${password:0:24}"
  fi

  if printf '%s' "$base_url" | grep -q '^https://'; then
    secure_cookie="true"
  else
    secure_cookie="false"
  fi

  mkdir -p "$INSTALL_DIR/app/data"
  cat > "$INSTALL_DIR/app/.env" <<EOF
SUBMANAGER_ADMIN_PASSWORD=$password
SUBMANAGER_SECRET_KEY=$secret
SUBMANAGER_PUBLIC_BASE_URL=$base_url
SUBMANAGER_PORT=$PORT
SUBMANAGER_SECURE_COOKIE=$secure_cookie
EOF

  chmod 600 "$INSTALL_DIR/app/.env"
  printf '%s\n' "$password" > "$INSTALL_DIR/admin-password.txt"
  chmod 600 "$INSTALL_DIR/admin-password.txt"
}

start_service() {
  cd "$INSTALL_DIR/app"
  docker compose up -d --build
}

print_summary() {
  local base_url password
  base_url="$(grep '^SUBMANAGER_PUBLIC_BASE_URL=' "$INSTALL_DIR/app/.env" | cut -d= -f2-)"
  password="$(cat "$INSTALL_DIR/admin-password.txt" 2>/dev/null || grep '^SUBMANAGER_ADMIN_PASSWORD=' "$INSTALL_DIR/app/.env" | cut -d= -f2-)"
  cat <<EOF

${APP_NAME} 已安装完成

访问地址：
  $base_url

初始管理密码：
  $password

密码保存位置：
  cat $INSTALL_DIR/admin-password.txt

配置文件：
  $INSTALL_DIR/app/.env

常用命令：
  cd $INSTALL_DIR/app && docker compose ps
  cd $INSTALL_DIR/app && docker compose logs -f
  cd $INSTALL_DIR/app && docker compose restart

如果你使用 1Panel/Nginx 反向代理，请把域名反代到：
  http://127.0.0.1:$PORT
EOF
}

main() {
  require_root
  install_base_tools
  install_docker_if_needed
  download_source
  write_env_file
  start_service
  print_summary
}

main "$@"
