#!/usr/bin/env python3
import json
import sys


def main():
    args = sys.argv[1:]
    if args[:2] == ["base", "+form-detail"]:
        print(
            json.dumps(
                {
                    "data": {
                        "base_token": "mock_base_token",
                        "questions": [
                            {"name": "作品标题", "type": "text", "required": True},
                            {"name": "作品链接", "type": "url", "required": True},
                            {"name": "作品简介", "type": "text", "required": True},
                            {"name": "投稿到频道", "type": "singleSelect", "options": [{"name": "超级个体空间站"}, {"name": "另一个频道"}]},
                            {"name": "我已阅读并同意版权及免责声明", "type": "checkbox", "required": True},
                            {"name": "上传作品封面图", "type": "attachment", "required": True},
                        ],
                    }
                },
                ensure_ascii=False,
            )
        )
        return

    if args[:2] == ["base", "+record-list"]:
        print(
            json.dumps(
                {
                    "data": {
                        "fields": ["标题", "知识库链接", "摘要", "封面图片", "发布时间", "同步时间"],
                        "record_id_list": ["rec_old", "rec_new"],
                        "data": [
                            [
                                "旧文章",
                                "https://example.com/old",
                                "旧简介",
                                [{"file_token": "old_cover", "name": "old.png", "size": 1}],
                                "2026-05-01 10:00:00",
                                "2026-05-01 10:00:00",
                            ],
                            [
                                "新文章",
                                "[新链接](https://example.com/new)",
                                "新简介",
                                [{"file_token": "new_cover", "name": "new.png", "size": 2}],
                                "2026-05-31 10:00:00",
                                "2026-05-31 10:00:00",
                            ],
                        ],
                    }
                },
                ensure_ascii=False,
            )
        )
        return

    if args[:2] == ["api", "POST"]:
        print(json.dumps({"code": 0, "data": {"can_submit_again": True}, "msg": "success"}, ensure_ascii=False))
        return

    if args[:2] == ["base", "+form-submit"]:
        print(json.dumps({"ok": True, "data": {"can_submit_again": True}}, ensure_ascii=False))
        return

    print(json.dumps({"error": f"unsupported mock command: {' '.join(args)}"}, ensure_ascii=False), file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
