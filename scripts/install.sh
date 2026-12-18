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
#   2. 已安装旧版时整目录备份到 ~/.workbuddy/skill-backups/<名字>-<时间戳>
#   3. 镜像到 ~/.workbuddy/skills/talking-head-video-pipeline（排除 __pycache__/.DS_Store）
#   4. 跑 check_env.py 与 selftest.py，把结论打出来
# 豆包安装: bash scripts/install.sh pkg.zip --doubao
# 环境变量: WORKBUDDY_SKILLS_DIR / DOUBAO_SKILLS_DIR 可覆盖安装根目录
set -euo pipefail

NAME="talking-head-video-pipeline"
HOST_MODE="workbuddy"
SKILLS_DIR="${WORKBUDDY_SKILLS_DIR:-$HOME/.workbuddy/skills}"
TARGET="$SKILLS_DIR/$NAME"
BACKUP_ROOT="$HOME/.workbuddy/skill-backups"
DRY_RUN=0
SRC_ARG=""

for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=1 ;;
    --doubao) HOST_MODE="doubao" ;;
    --workbuddy) HOST_MODE="workbuddy" ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) SRC_ARG="$arg" ;;
  esac
done

if [ "$HOST_MODE" = "doubao" ]; then
  if [ "$(uname -s)" != "Darwin" ]; then
    die "--doubao 当前自动安装目标仅支持 macOS；请在豆包 Skill 管理界面手动导入"
  fi
  SKILLS_DIR="${DOUBAO_SKILLS_DIR:-$HOME/Library/Application Support/Doubao/Default/.doubao/agent_mode/workspace/.user_skills}"
  TARGET="$SKILLS_DIR/$NAME"
fi

say() { printf '%s\n' "$*"; }
die() { printf '✗ %s\n' "$*" >&2; exit 1; }

# ---------- 1. 解析来源 ----------
TMP_DIR=""
cleanup() { [ -n "$TMP_DIR" ] && rm -rf "$TMP_DIR"; }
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
say "宿主: $HOST_MODE"
say "目标: $TARGET"

# ---------- 2. 备份 ----------
if [ -d "$TARGET" ] && [ "$DRY_RUN" -eq 0 ]; then
  STAMP="$(date +%Y%m%d-%H%M%S)"
  mkdir -p "$BACKUP_ROOT"
  cp -R "$TARGET" "$BACKUP_ROOT/$NAME-$STAMP"
  say "已备份旧版 → $BACKUP_ROOT/$NAME-$STAMP"
fi

if [ "$DRY_RUN" -eq 1 ]; then
  say "（dry-run）将把 $SRC_ROOT 镜像到 $TARGET，然后跑 check_env + selftest"
  exit 0
fi

# ---------- 3. 镜像 ----------
mkdir -p "$SKILLS_DIR"
mkdir -p "$TARGET"
if command -v rsync >/dev/null 2>&1; then
  rsync -a --exclude '__pycache__' --exclude '.DS_Store' "$SRC_ROOT"/ "$TARGET"/
else
  cp -R "$SRC_ROOT"/. "$TARGET"/
  find "$TARGET" -name '__pycache__' -type d -prune -exec rm -rf {} + 2>/dev/null || true
fi
say "已安装文件: $(find "$TARGET" -type f | wc -l | tr -d ' ') 个"

# ---------- 4. 校验 ----------
PY="${PYTHON:-python3}"
say ""
say "== 环境自检 =="
set +e
if [ "$HOST_MODE" = "workbuddy" ]; then
  "$PY" "$TARGET/scripts/check_env.py" --write-env "$HOME/.workbuddy/video-pipeline/env.sh" >/dev/null 2>&1
  ENV_RC=$?
else
  ENV_RC=0
fi
"$PY" "$TARGET/scripts/check_env.py" | sed -n '1,12p'
say ""
say "== 包自检 =="
"$PY" "$TARGET/scripts/selftest.py"
ST_RC=$?
set -e

say ""
if [ "$ST_RC" -eq 0 ]; then
  if [ "$HOST_MODE" = "workbuddy" ]; then
    say "✓ 安装完成。阶段 B 渲染前先执行: source $HOME/.workbuddy/video-pipeline/env.sh"
  else
    say "✓ 文件已安装到豆包 Desktop Skill 目录。请刷新/重启豆包后运行包自检。"
  fi
else
  say "✗ 包装上了，但自检没过，按上面的 FAIL 项修完再用（旧版在 $BACKUP_ROOT）"
fi
say "提示: 重启 WorkBuddy 或刷新 Skill 列表后生效。"
exit "$ST_RC"