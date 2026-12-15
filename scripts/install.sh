#!/usr/bin/env bash
# 口播视频流水线 Skill · 一键安装 / 升级（v3.8 新增）
#
# 用法:
#   bash scripts/install.sh                        # 从当前目录（包内）安装
#   bash scripts/install.sh path/to/pkg.zip        # 从 zip 安装
#   bash scripts/install.sh path/to/talking-head-video-pipeline   # 从解压目录安装
#   bash scripts/install.sh pkg.zip --dry-run      # 只预演，不落盘
#
# 行为:
#   1. 校验来源包里有 SKILL.md
#   2. 已安装旧版时整目录备份到 ~/.agents/skill-backups/<名字>-<时间戳>
#   3. 镜像到 ~/.agents/skills/talking-head-video-pipeline（排除 __pycache__/.DS_Store）
#   4. 跑 v5_env.py 与 v5_selftest.py，把结论打出来
# 环境变量: WORKBUDDY_SKILLS_DIR 可覆盖安装根目录
set -euo pipefail

NAME="talking-head-video-pipeline"
if [ -n "${SKILL_INSTALL_DIR:-}" ]; then
  SKILLS_DIR="$SKILL_INSTALL_DIR"
elif [ -n "${WORKBUDDY_SKILLS_DIR:-}" ]; then
  SKILLS_DIR="$WORKBUDDY_SKILLS_DIR"
elif [ -d "$HOME/.agents/skills/$NAME" ]; then
  SKILLS_DIR="$HOME/.agents/skills"
elif [ -d "$HOME/.workbuddy/skills/$NAME" ]; then
  SKILLS_DIR="$HOME/.workbuddy/skills"
else
  SKILLS_DIR="$HOME/.agents/skills"
fi
TARGET="$SKILLS_DIR/$NAME"
BACKUP_ROOT="${SKILL_BACKUP_DIR:-$HOME/.agents/skill-backups}"
DRY_RUN=0
SRC_ARG=""

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) SRC_ARG="$arg" ;;
  esac
done

say() { printf '%s\n' "$*"; }
die() { printf '✗ %s\n' "$*" >&2; exit 1; }

# ---------- 1. 解析来源 ----------
TMP_DIR=""
cleanup() {
  if [ -n "$TMP_DIR" ]; then
    rm -rf "$TMP_DIR"
  fi
  return 0
}
trap cleanup EXIT

if [ -z "$SRC_ARG" ]; then
  # 从包内执行：脚本所在目录的上一级就是包根
  SRC_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
  [ -f "$SRC_ROOT/SKILL.md" ] || die "当前目录不是 skill 包（找不到 SKILL.md）"
  say "来源: 本地包 $SRC_ROOT"
elif [ -d "$SRC_ARG" ]; then
  if [ -f "$SRC_ARG/SKILL.md" ]; then
    SRC_ROOT="$(cd "$SRC_ARG" && pwd)"
  elif [ -f "$SRC_ARG/$NAME/SKILL.md" ]; then
    SRC_ROOT="$(cd "$SRC_ARG/$NAME" && pwd)"
  else
    die "目录里没有 SKILL.md: $SRC_ARG"
  fi
  say "来源: 目录 $SRC_ROOT"
elif [ -f "$SRC_ARG" ]; then
  TMP_DIR="$(mktemp -d)"
  unzip -q "$SRC_ARG" -d "$TMP_DIR" || die "解压失败: $SRC_ARG"
  if [ -f "$TMP_DIR/$NAME/SKILL.md" ]; then
    SRC_ROOT="$TMP_DIR/$NAME"
  elif [ -f "$TMP_DIR/SKILL.md" ]; then
    SRC_ROOT="$TMP_DIR"
  else
    die "zip 里找不到 $NAME/SKILL.md"
  fi
  say "来源: zip $SRC_ARG"
else
  die "来源不存在: $SRC_ARG"
fi

VERSION="$(cat "$SRC_ROOT/VERSION" 2>/dev/null || echo unknown)"
say "版本: v$VERSION"
say "目标: $TARGET"

# ---------- 2. 备份 ----------
if [ -d "$TARGET" ] && [ "$DRY_RUN" -eq 0 ]; then
  STAMP="$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$BACKUP_ROOT"
  cp -R "$TARGET" "$BACKUP_ROOT/$NAME-$STAMP"
  say "已备份旧版 → $BACKUP_ROOT/$NAME-$STAMP"
fi

if [ "$DRY_RUN" -eq 1 ]; then
  say "（dry-run）将把 $SRC_ROOT 镜像到 $TARGET，然后跑 v5_env + v5_selftest"
  exit 0
fi

# ---------- 3. 镜像 ----------
mkdir -p "$SKILLS_DIR"
mkdir -p "$TARGET"
if command -v rsync >/dev/null 2>&1; then
  rsync -a --delete --exclude '.git' --exclude '__pycache__' --exclude '.DS_Store' "$SRC_ROOT"/ "$TARGET"/
else
  find "$TARGET" -mindepth 1 -maxdepth 1 -exec rm -rf {} + 2>/dev/null || true
  cp -R "$SRC_ROOT"/. "$TARGET"/
  find "$TARGET" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
  rm -rf "$TARGET/.git"
fi
say "已安装文件: $(find "$TARGET" -type f | wc -l | tr -d ' ') 个"

# ---------- 4. 校验 ----------
PY="${PYTHON:-python3}"
say ""
say "== 环境自检 =="
set +e
"$PY" "$TARGET/scripts/v5_env.py"
ENV_RC=$?
say ""
say "== 包自检 =="
"$PY" "$TARGET/scripts/v5_selftest.py"
ST_RC=$?
set -e

say ""
if [ "$ST_RC" -eq 0 ]; then
  say "✓ V5 Skill 安装完成。新会话中运行 scripts/v5_env.py 检查本机能力。"
  say "提示: 重启豆包或刷新 Skill 列表后生效。"
  exit 0
else
  say "✗ 包装上了，但自检没过，按上面的 FAIL 项修完再用（旧版在 $BACKUP_ROOT）"
  say "提示: 重启豆包或刷新 Skill 列表后生效。"
  exit "$ST_RC"
fi