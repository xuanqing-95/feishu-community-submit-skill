# Feishu Community Submit Skill

A Codex skill for submitting Feishu/Lark content to a Feishu Base form.

It supports:

- latest row from a Feishu Base table
- a specific Base record
- manual title/link/summary/cover input
- Feishu Doc or Wiki links
- configurable form field mapping
- configurable default channel

## Quick Check

Run the offline smoke test:

```bash
cd feishu-community-submit
bash tests/run_smoke.sh
```

## Quick Use

Create a config from the example:

```bash
cp feishu-community-submit/submit_config.example.json feishu-community-submit/submit_config.json
```

Edit `submit_config.json`, then preview:

```bash
python3 feishu-community-submit/scripts/submit.py --config feishu-community-submit/submit_config.json
```

Submit after checking the preview:

```bash
python3 feishu-community-submit/scripts/submit.py --config feishu-community-submit/submit_config.json --yes
```
