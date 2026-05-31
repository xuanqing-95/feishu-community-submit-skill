#!/usr/bin/env python3
import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path


DEFAULT_MAPPING = {
    "title": "作品标题",
    "link": "作品链接",
    "summary": "作品简介",
    "cover": "上传作品封面图",
    "channel": "投稿到频道",
    "disclaimer": "我已阅读并同意版权及免责声明",
}

DEFAULT_SOURCE_FIELDS = {
    "title": "标题",
    "link": "知识库链接",
    "summary": "摘要",
    "cover": "封面图片",
}


def run_lark(args):
    proc = subprocess.run(
        ["lark-cli", *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    if proc.returncode != 0:
        message = (proc.stdout + proc.stderr).strip()
        if "--as bot" in " ".join(args) or "bot" in " ".join(args):
            message = f"{message}\nHint: 当前 bot 无法访问来源或目标表单，请检查飞书应用权限和文档授权。"
        raise RuntimeError(message)
    out = proc.stdout.strip()
    try:
        return json.loads(out)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"lark-cli returned non-JSON output:\n{out}") from exc


def load_config(path):
    if not path:
        return {}
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def pick(cli_value, config, key, default=None):
    return cli_value if cli_value not in (None, "") else config.get(key, default)


def parse_time(value):
    if not value:
        return datetime.min
    if isinstance(value, (int, float)):
        value = str(value)
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            pass
    return datetime.min


def markdown_link_to_url(value):
    if not isinstance(value, str):
        return value or ""
    match = re.search(r"\]\((https?://[^)]+)\)", value)
    return match.group(1) if match else value


def extract_doc_title(url):
    if not url:
        return ""
    clean = url.split("?")[0].rstrip("/")
    return clean.rsplit("/", 1)[-1] if "/" in clean else clean


def normalize_cover(value, cover_file=None, cover_token=None):
    if cover_token:
        return [{"file_token": cover_token, "name": Path(cover_file or "cover.png").name, "size": 0}]
    if cover_file:
        return [{"path": cover_file, "name": Path(cover_file).name, "size": Path(cover_file).stat().st_size}]
    if not value:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [value]
    if isinstance(value, str):
        return [{"file_token": value, "name": "cover.png", "size": 0}]
    return []


def get_form_schema(form_share_token, identity):
    try:
        return run_lark(
            [
                "base",
                "+form-detail",
                "--share-token",
                form_share_token,
                "--as",
                identity,
                "--format",
                "json",
            ]
        )
    except RuntimeError:
        return {}


def walk_values(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk_values(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk_values(child)


def form_field_names(schema):
    names = set()
    for item in walk_values(schema):
        for key in ("name", "title", "field_name", "question"):
            if isinstance(item.get(key), str):
                names.add(item[key])
    return names


def form_option_values(schema):
    values = set()
    for item in walk_values(schema):
        for key in ("text", "name", "value", "label"):
            if isinstance(item.get(key), str):
                values.add(item[key])
    return values


def form_base_token(schema):
    for item in walk_values(schema):
        token = item.get("base_token")
        if isinstance(token, str) and token:
            return token
    return ""


def latest_record(payload, latest_by):
    data = payload["data"]
    fields = data["fields"]
    rows = data["data"]
    record_ids = data.get("record_id_list", [])
    indexes = [fields.index(field) for field in latest_by if field in fields]

    best = None
    for index, row in enumerate(rows):
        times = tuple(parse_time(row[field_index]) for field_index in indexes)
        key = (*times, index)
        if best is None or key > best[0]:
            best = (key, row, record_ids[index] if index < len(record_ids) else "")

    if best is None:
        raise RuntimeError("No records returned from source Base.")
    return best[1], best[2], fields


def base_record_by_id(payload, record_id):
    data = payload["data"]
    fields = data["fields"]
    rows = data["data"]
    record_ids = data.get("record_id_list", [])
    for index, row in enumerate(rows):
        if index < len(record_ids) and record_ids[index] == record_id:
            return row, record_id, fields
    raise RuntimeError(f"Record not found: {record_id}")


def fetch_base_content(source, identity, args):
    field_map = {**DEFAULT_SOURCE_FIELDS, **source.get("fields", {})}
    latest_by = source.get("latest_by") or [source.get("publish_field", "发布时间"), source.get("sync_field", "同步时间")]
    selected_fields = list(dict.fromkeys([*field_map.values(), *latest_by]))

    base_token = pick(args.source_base_token, source, "base_token")
    table_id = pick(args.source_table_id, source, "table_id")
    if not base_token or not table_id:
        raise RuntimeError("Base source requires base_token and table_id.")

    record_args = [
        "base",
        "+record-list",
        "--base-token",
        base_token,
        "--table-id",
        table_id,
        "--limit",
        str(args.limit),
        "--as",
        identity,
        "--format",
        "json",
    ]
    view_id = pick(args.source_view_id, source, "view_id")
    if view_id:
        record_args.extend(["--view-id", view_id])
    for field in selected_fields:
        record_args.extend(["--field-id", field])

    records = run_lark(record_args)
    if source.get("type") == "base-record":
        record_id = pick(args.record_id, source, "record_id")
        if not record_id:
            raise RuntimeError("base-record source requires record_id.")
        row, record_id, fields = base_record_by_id(records, record_id)
    else:
        row, record_id, fields = latest_record(records, latest_by)

    values = {field: row[index] for index, field in enumerate(fields)}
    covers = normalize_cover(values.get(field_map["cover"]), args.cover_file, args.cover_token)
    return {
        "source_type": source.get("type", "base-latest"),
        "record_id": record_id,
        "title": values.get(field_map["title"]) or "",
        "link": markdown_link_to_url(values.get(field_map["link"])),
        "summary": values.get(field_map["summary"]) or "",
        "cover": covers,
    }


def fetch_manual_content(args):
    return {
        "source_type": "manual",
        "record_id": "",
        "title": args.title or "",
        "link": args.link or "",
        "summary": args.summary or "",
        "cover": normalize_cover(None, args.cover_file, args.cover_token),
    }


def fetch_doc_content(source_type, args):
    link = args.link or args.source_url
    title = args.title or extract_doc_title(link)
    return {
        "source_type": source_type,
        "record_id": "",
        "title": title,
        "link": link or "",
        "summary": args.summary or "",
        "cover": normalize_cover(None, args.cover_file, args.cover_token),
    }


def validate_content(content, mapping, channel, schema):
    missing = [key for key in ("title", "link", "summary") if not content.get(key)]
    if missing:
        raise RuntimeError(f"Missing required content: {', '.join(missing)}")
    if mapping.get("cover") and not content.get("cover"):
        raise RuntimeError("Missing cover. Provide a Base attachment, --cover-token, or use a form mapping without cover.")
    if schema:
        names = form_field_names(schema)
        missing_fields = [name for name in mapping.values() if name and name not in names]
        if missing_fields:
            raise RuntimeError(f"Form fields not found: {', '.join(missing_fields)}")
        if channel and mapping.get("channel"):
            options = form_option_values(schema)
            if options and channel not in options:
                raise RuntimeError(f"Channel not found in form options: {channel}")


def build_submit_content(content, mapping, channel):
    payload = {
        mapping["title"]: content["title"],
        mapping["link"]: content["link"],
        mapping["summary"]: content["summary"],
    }
    if channel and mapping.get("channel"):
        payload[mapping["channel"]] = channel
    if mapping.get("disclaimer"):
        payload[mapping["disclaimer"]] = True
    if mapping.get("cover") and content.get("cover"):
        cover = content["cover"][0]
        if "path" in cover:
            return payload
        if "file_token" not in cover:
            raise RuntimeError("Cover attachment does not contain file_token.")
        payload[mapping["cover"]] = [
            {
                "file_token": cover["file_token"],
                "name": cover.get("name", "cover.png"),
                "size": cover.get("size", 0),
            }
        ]
    return payload


def uses_local_cover(content):
    return bool(content.get("cover") and "path" in content["cover"][0])


def submit_with_local_cover(form_share_token, identity, schema, fields, cover_field, cover_path):
    base_token = form_base_token(schema)
    if not base_token:
        raise RuntimeError("Local cover upload requires form-detail data.base_token. Use --cover-token if form detail is unavailable.")
    result = run_lark(
        [
            "base",
            "+form-submit",
            "--share-token",
            form_share_token,
            "--base-token",
            base_token,
            "--json",
            json.dumps(
                {"fields": fields, "attachments": {cover_field: [cover_path]}},
                ensure_ascii=False,
            ),
            "--as",
            identity,
            "--format",
            "json",
        ]
    )
    return result


def main():
    parser = argparse.ArgumentParser(description="Submit Feishu/Lark content to a Feishu Base form.")
    parser.add_argument("--config")
    parser.add_argument("--source", choices=["base-latest", "base-record", "manual", "doc", "wiki"])
    parser.add_argument("--form-share-token")
    parser.add_argument("--channel")
    parser.add_argument("--as-identity", choices=["user", "bot"])
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--dry-run", action="store_true")

    parser.add_argument("--source-base-token")
    parser.add_argument("--source-table-id")
    parser.add_argument("--source-view-id")
    parser.add_argument("--record-id")
    parser.add_argument("--limit", type=int, default=200)

    parser.add_argument("--title")
    parser.add_argument("--link")
    parser.add_argument("--source-url")
    parser.add_argument("--summary")
    parser.add_argument("--cover-token")
    parser.add_argument("--cover-file")

    args = parser.parse_args()
    config = load_config(args.config)
    source_config = dict(config.get("source") or {})
    source_type = pick(args.source, source_config, "type", "base-latest")
    source_config["type"] = source_type

    form_share_token = pick(args.form_share_token, config, "form_share_token")
    if not form_share_token:
        raise RuntimeError("Missing form_share_token. Provide --form-share-token or config.form_share_token.")

    identity = pick(args.as_identity, config, "identity", "user")
    channel = pick(args.channel, config, "default_channel")
    mapping = {**DEFAULT_MAPPING, **(config.get("mapping") or {})}

    if source_type in ("base-latest", "base-record"):
        content = fetch_base_content(source_config, identity, args)
    elif source_type == "manual":
        content = fetch_manual_content(args)
    elif source_type in ("doc", "wiki"):
        content = fetch_doc_content(source_type, args)
    else:
        raise RuntimeError(f"Unsupported source: {source_type}")

    schema = get_form_schema(form_share_token, identity)
    validate_content(content, mapping, channel, schema)
    submit_content = build_submit_content(content, mapping, channel)
    local_cover = uses_local_cover(content)
    submit_data = {"share_token": form_share_token, "content": submit_content}
    if local_cover:
        submit_data = {
            "share_token": form_share_token,
            "fields": submit_content,
            "attachments": {mapping["cover"]: [content["cover"][0]["path"]]},
        }
    preview = {
        "source_type": content["source_type"],
        "record_id": content.get("record_id", ""),
        "title": content["title"],
        "link": content["link"],
        "channel": channel,
        "submit_data": submit_data,
    }

    if args.dry_run or not args.yes:
        preview["dry_run"] = True
        preview["hint"] = "Add --yes to submit."
        print(json.dumps(preview, ensure_ascii=False, indent=2))
        return

    if local_cover:
        result = submit_with_local_cover(
            form_share_token,
            identity,
            schema,
            submit_content,
            mapping["cover"],
            content["cover"][0]["path"],
        )
    else:
        result = run_lark(
            [
                "api",
                "POST",
                "/open-apis/base/v3/bases/tables/forms/submit",
                "--as",
                identity,
                "--data",
                json.dumps(submit_data, ensure_ascii=False),
            ]
        )
    print(
        json.dumps(
            {
                "submitted": True,
                "source_type": content["source_type"],
                "record_id": content.get("record_id", ""),
                "title": content["title"],
                "channel": channel,
                "result": result,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
