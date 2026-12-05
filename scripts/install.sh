#!/usr/bin/env bash
# Link skills/council into the skill folder of each agent tool found on this machine:
# ~/.claude/skills (Claude Code) and ~/.agents/skills (Codex).
#
# Usage:
#   scripts/install.sh              create or repair the links
#   scripts/install.sh --uninstall  remove only the links that point into this repo
#
# You can run it more than once. It never overwrites a real file or folder,
# and it never touches the seats file or the receipts. It exits 1 if it refused anything.
set -euo pipefail

repo="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
src="$repo/skills/council"

# "<folder that shows the tool is installed>:<its skill root>"
tools=("$HOME/.claude:$HOME/.claude/skills" "$HOME/.codex:$HOME/.agents/skills")

mode="install"
case "${1:-}" in
  "") ;;
  --uninstall) mode="uninstall" ;;
  -h|--help) sed -n '2,10p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  *) echo "Unknown option: $1" >&2; exit 2 ;;
esac

refused=0

install_one() {
  local dest="$1"
  if [ -L "$dest" ]; then
    local now
    now="$(readlink "$dest")"
    if [ "$now" = "$src" ]; then
      echo "ok       $dest"
    else
      echo "REFUSED  $dest is a link to $now" >&2
      refused=1
    fi
  elif [ -e "$dest" ]; then
    echo "REFUSED  $dest is a real file or folder" >&2
    refused=1
  else
    mkdir -p "$(dirname "$dest")"
    ln -s "$src" "$dest"
    echo "linked   $dest -> $src"
  fi
}

uninstall_one() {
  local dest="$1"
  if [ -L "$dest" ] && [ "$(readlink "$dest")" = "$src" ]; then
    rm "$dest"
    echo "removed  $dest"
  elif [ -L "$dest" ] || [ -e "$dest" ]; then
    echo "skipped  $dest was not made by this repo"
  fi
}

for tool in "${tools[@]}"; do
  tool_home="${tool%%:*}"
  dest="${tool#*:}/council"
  if [ "$mode" = "uninstall" ]; then
    uninstall_one "$dest"
  elif [ -d "$tool_home" ]; then
    install_one "$dest"
  else
    echo "skipped  $tool_home not found"
  fi
done

if [ "$refused" -ne 0 ]; then
  echo "Some links were refused. Nothing was overwritten." >&2
  exit 1
fi
