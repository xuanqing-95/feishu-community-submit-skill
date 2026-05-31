#!/usr/bin/env python3
import argparse
import json
import re
import subprocess
import sys
from datetime import datetime


def run_lark(args):
    proc = subprocess.run(
        ["lark-cli", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stdout + proc.stderr).strip())
    out = proc.stdout.strip()
    try:
        return json.loads(out)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"lark-cli returned non-JSON output:\n{out}") from exc


def parse_time(value):
    if not value:
        return datetime.min
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            pass
    return datetime.min


def markdown_link_to_url(value):
    if not isinstance(value, str):
        return value or ""
    match = re.search(r"\]\((https?://[^)]+)\)", value)
    return match.group(1) if match else value


def latest_record(payload, publish_field, sync_field):
    data = payload["data"]
    fields = data["fields"]
    rows = data["data"]
    record_ids = data.get("record_id_list", [])

    publish_idx = fields.index(publish_field) if publish_field in fields else None
    sync_idx = fields.index(sync_field) if sync_field in fields else None

    best = None
    for index, row in enumerate(rows):
        publish_time = parse_time(row[publish_idx]) if publish_idx is not None else datetime.min
        sync_time = parse_time(row[sync_idx]) if sync_idx is not None else datetime.min
        key = (publish_time, sync_time, index)
        if best is None or key > best[0]:
            best = (key, row, record_ids[index] if index < len(record_ids) else "")

    if best is None:
        raise RuntimeError("No records returned from source Base.")
    return best[1], best[2], fields


def build_content(args, row, fields):
    values = {field: row[index] for index, field in enumerate(fields)}

    title = values.get(args.source_title_field) or ""
    link = markdown_link_to_url(values.get(args.source_link_field))
    summary = values.get(args.source_summary_field) or ""
    covers = values.get(args.source_cover_field) or []

    if not title:
        raise RuntimeError(f"Missing title field: {args.source_title_field}")
    if not link:
        raise RuntimeError(f"Missing link field: {args.source_link_field}")
    if not summary:
        raise RuntimeError(f"Missing summary field: {args.source_summary_field}")
    if not covers or not isinstance(covers, list):
        raise RuntimeError(f"Missing cover attachment field: {args.source_cover_field}")

    cover = covers[0]
    if "file_token" not in cover:
        raise RuntimeError("Cover attachment does not contain file_token.")

    # Keep this insertion order. The Feishu form submit endpoint may mis-convert
    # the channel select field if the attachment field is placed before it.
    content = {
        args.form_title_field: title,
        args.form_link_field: link,
        args.form_summary_field: summary,
        args.form_channel_field: args.channel,
        args.form_disclaimer_field: True,
        args.form_cover_field: [
            {
                "file_token": cover["file_token"],
                "name": cover.get("name", "cover.png"),
                "size": cover.get("size", 0),
            }
        ],
    }
    return content, title, link


def main():
    parser = argparse.ArgumentParser(
        description="Submit the latest article from a Feishu Base table to a Feishu Base form."
    )
    parser.add_argument("--source-base-token", required=True)
    parser.add_argument("--source-table-id", required=True)
    parser.add_argument("--form-share-token", required=True)
    parser.add_argument("--channel", required=True)
    parser.add_argument("--as-identity", default="user", choices=["user", "bot"])
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--dry-run", action="store_true")

    parser.add_argument("--source-title-field", default="标题")
    parser.add_argument("--source-link-field", default="知识库链接")
    parser.add_argument("--source-summary-field", default="摘要")
    parser.add_argument("--source-cover-field", default="封面图片")
    parser.add_argument("--source-publish-field", default="发布时间")
    parser.add_argument("--source-sync-field", default="同步时间")

    parser.add_argument("--form-title-field", default="作品标题")
    parser.add_argument("--form-link-field", default="作品链接")
    parser.add_argument("--form-summary-field", default="作品简介")
    parser.add_argument("--form-cover-field", default="上传作品封面图")
    parser.add_argument("--form-channel-field", default="投稿到频道")
    parser.add_argument("--form-disclaimer-field", default="我已阅读并同意版权及免责声明")

    args = parser.parse_args()

    selected_fields = [
        args.source_title_field,
        args.source_link_field,
        args.source_summary_field,
        args.source_cover_field,
        args.source_publish_field,
        args.source_sync_field,
    ]

    record_args = [
        "base",
        "+record-list",
        "--base-token",
        args.source_base_token,
        "--table-id",
        args.source_table_id,
        "--limit",
        str(args.limit),
        "--as",
        args.as_identity,
        "--format",
        "json",
    ]
    for field in selected_fields:
        record_args.extend(["--field-id", field])

    records = run_lark(record_args)
    row, record_id, fields = latest_record(records, args.source_publish_field, args.source_sync_field)
    content, title, link = build_content(args, row, fields)

    submit_data = {"share_token": args.form_share_token, "content": content}

    if args.dry_run:
        print(json.dumps({"record_id": record_id, "title": title, "link": link, "submit_data": submit_data}, ensure_ascii=False, indent=2))
        return

    result = run_lark(
        [
            "api",
            "POST",
            "/open-apis/base/v3/bases/tables/forms/submit",
            "--as",
            args.as_identity,
            "--data",
            json.dumps(submit_data, ensure_ascii=False),
        ]
    )
    print(json.dumps({"submitted": True, "record_id": record_id, "title": title, "channel": args.channel, "result": result}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
