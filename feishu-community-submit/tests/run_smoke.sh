#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TMP_DIR="$(mktemp -d /private/tmp/feishu-submit-smoke.XXXXXX)"
trap 'rm -rf "$TMP_DIR"' EXIT

cp "$ROOT/tests/mock_lark_cli.py" "$TMP_DIR/lark-cli"
chmod +x "$TMP_DIR/lark-cli"
export PATH="$TMP_DIR:$PATH"

python3 "$ROOT/scripts/submit.py" \
  --source manual \
  --form-share-token mock_form \
  --title "手动文章" \
  --link "https://example.com/manual" \
  --summary "手动简介" \
  --cover-token manual_cover \
  --channel "超级个体空间站"

python3 "$ROOT/scripts/submit.py" \
  --source base-latest \
  --source-base-token mock_source_base \
  --source-table-id mock_table \
  --form-share-token mock_form \
  --channel "超级个体空间站" \
  --yes

python3 "$ROOT/scripts/submit.py" \
  --source wiki \
  --form-share-token mock_form \
  --link "https://example.feishu.cn/wiki/mocktoken" \
  --title "知识库文章" \
  --summary "知识库简介" \
  --cover-token wiki_cover \
  --channel "另一个频道" \
  --yes

echo "smoke tests passed"
