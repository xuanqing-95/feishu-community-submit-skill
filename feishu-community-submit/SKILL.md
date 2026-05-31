---
name: feishu-community-submit
description: Submit Feishu/Lark content to a Feishu Base form from a Base record, latest Base row, Doc/Wiki link, or manual fields. Use when the user asks to post, submit, contribute, or publish content to a Feishu community/channel form.
---

# Feishu Community Submit

Use this skill to submit Feishu/Lark content to a Feishu Base form. Assume the user already has `lark-cli` installed and authenticated.

The skill covers the common posting workflow:

1. Resolve content from Base, Doc/Wiki, or manual input.
2. Map content fields to the target form fields.
3. Validate required content and channel.
4. Submit through `lark-cli` raw API.

## Requirements

- `lark-cli` is installed and logged in.
- Default to `--as user`; use `--as-identity bot` only when requested.
- Do not use browser submission unless the user explicitly asks for it.
- Do not truncate or rewrite title/summary without asking.

## Quick Run

Create a config from `submit_config.example.json`, then run:

```bash
python3 scripts/submit.py --config submit_config.json --yes
```

Without `--yes`, the script prints a dry-run preview and does not submit.

Override the configured channel:

```bash
python3 scripts/submit.py --config submit_config.json --channel "另一个频道" --yes
```

Manual submission:

```bash
python3 scripts/submit.py \
  --source manual \
  --form-share-token <share_token> \
  --title "标题" \
  --link "https://example.com" \
  --summary "简介" \
  --cover-file ./cover.png \
  --channel "目标频道" \
  --yes
```

Doc/Wiki link submission:

```bash
python3 scripts/submit.py \
  --source wiki \
  --form-share-token <share_token> \
  --link "https://example.feishu.cn/wiki/xxxx" \
  --title "标题" \
  --summary "简介" \
  --cover-token <file_token> \
  --channel "目标频道" \
  --yes
```

## Config

Use config for defaults and field mapping:

```json
{
  "form_share_token": "YOUR_FORM_SHARE_TOKEN",
  "default_channel": "YOUR_DEFAULT_CHANNEL",
  "identity": "user",
  "source": {
    "type": "base-latest",
    "base_token": "YOUR_BASE_TOKEN",
    "table_id": "YOUR_TABLE_ID",
    "latest_by": ["发布时间", "同步时间"]
  },
  "mapping": {
    "title": "作品标题",
    "link": "作品链接",
    "summary": "作品简介",
    "cover": "上传作品封面图",
    "channel": "投稿到频道",
    "disclaimer": "我已阅读并同意版权及免责声明"
  }
}
```

Command-line arguments override config values.

## Source Types

- `base-latest`: select the newest Base row by `source.latest_by`.
- `base-record`: submit a specific Base row by `record_id`.
- `manual`: submit explicit title/link/summary/cover values.
- `doc` or `wiki`: use a Feishu Doc/Wiki link as the submitted URL; provide summary and cover explicitly.

For Base URLs, extract:

- Source Base token: `/base/<token>`
- Source table id: `table=<table_id>`
- Optional view id: `view=<view_id>`

For form URLs, extract:

- Form share token: `/share/base/form/<share_token>`

## API Note

Use the raw API path:

```bash
lark-cli api POST /open-apis/base/v3/bases/tables/forms/submit --as user --data '<json>'
```

Keep channel before cover in the payload. Some form submit paths mis-convert channel fields when attachment handling runs first.

When the user provides `--cover-file`, the script uses `lark-cli base +form-submit` only for the local-file upload path because the CLI handles attachment upload to the target Base.

## Verification

A successful submit returns:

```json
{
  "code": 0,
  "data": {
    "can_submit_again": true
  },
  "msg": "success"
}
```

Report the submitted title and channel. If submission fails, report the exact API error and do not silently switch to browser submission.

## Local Simulation

Run the smoke test without connecting to Feishu:

```bash
bash tests/run_smoke.sh
```

The test shadows `lark-cli` with `tests/mock_lark_cli.py` and verifies manual, Base latest, and Wiki submission paths.
