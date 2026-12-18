# LifeRecord

Personal life-record agent. Laptop collectors (microphone with VAD, clipboard,
browser history, active window) write raw events; a daily job renders one
Markdown note per day into an Obsidian vault, and an LLM writes daily reports
and monthly summaries.

## Layout

- `liferecord/` shared core: config, models, VAD/ASR, storage, LLM analyzer, scheduler, config UI
- `server/` LAN HTTP sync service that receives data from clients
- `clients/desktop/` laptop collectors; `clients/android/`, `clients/ios/` later
- `LifeRecordData/` your data (gitignored): `events/`, `state/`, `vault/` (open in Obsidian)

## Setup

1. Copy `config.example.toml` to `config.toml` and fill in API keys.
2. `pip install -e .[dev]`
3. `python main.py`
