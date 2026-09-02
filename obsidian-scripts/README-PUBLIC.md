# StartDay

An automated daily prep system for knowledge workers with ADHD. Combines Python scripts, Obsidian, and AI (Kiro/Claude) to eliminate the blank-page problem at the start of every workday.

---

## The Problem It Solves

Starting the day is hard when you have ADHD. There's a gap between "open laptop" and "actually working" that can swallow an hour — scanning emails, trying to remember what was urgent yesterday, rebuilding context from scratch.

StartDay closes that gap. Run one script, and by the time it finishes, your AI assistant has everything it needs to generate a structured daily note: your calendar, your task priorities, recent meeting notes, and relevant context from the past few days.

---

## How It Works

`startday.py` is the entry point. It runs a pre-flight sequence:

1. **Process task feed** — converts natural-language task entries into structured to-do items
2. **Check goal freshness** — flags if it's time for a weekly or monthly goal refresh
3. **Convert documents** — runs `pandoc` on any new Word docs in a watched folder
4. **Extract context** — pulls action items and updates from the most recent daily note

After the script finishes, you hand off to an AI assistant (I use Kiro) which handles the interactive steps: fetching live calendar, scanning recent emails, pulling Slack context, and generating the daily note.

---

## Architecture

```
startday.py                  # Orchestrator — runs the pre-flight sequence
process-running-tasks.py     # Parses a "running tasks" feed into structured to-dos
team-standup-prep.py         # Generates team standup agendas
manager-1on1-prep.py         # Generates 1:1 agendas (set MANAGER_NAME for your own manager)
daily-prep-checklist.py      # Validates that all prep steps completed
scan_emails.py               # Flags mail from people on your watch list
fetch_calendar.py            # Formats calendar JSON into the daily note
transcribe-audio.py          # Transcribes voice notes to markdown
people.config.example.json   # Template for your roster (copy to people.config.json)
```

---

## Setup

This system is built around a specific Obsidian vault structure. It won't work out of the box for everyone — it's designed to be adapted, not installed.

### Prerequisites

- Python 3.10+
- [Obsidian](https://obsidian.md) (free)
- `pandoc` (for document conversion): `brew install pandoc`
- An AI assistant that can read files and call APIs (I use [Kiro](https://kiro.dev))

### Vault structure it expects

```
Obsidian/
├── Daily Notes/          # One .md file per day (YYYY-MM-DD.md)
├── To-Dos/               # 11 category files (Strategic Planning.md, Admin.md, etc.)
├── Meetings and Events/  # Meeting notes by month (YYYY-MM/)
├── People/               # One page per person you work with regularly
├── Projects/             # Project pages with status and related tasks
└── .scripts/             # process-task-feed.py lives here
```

### Running it

```bash
python3 startday.py
```

Then hand off to your AI assistant with something like: *"Kick off my daily prep."*

---

## The Running Tasks Feed

The fastest part of the system is the running tasks feed. Throughout the day, you add tasks in plain English to a single file:

```
Add Task: Follow up with Dave about the SNAP coalition meeting (Strategic Planning)
Complete Task: Send informational requests for L5 role
Update Task: Review Lockers PR-FAQ - add due date 📅 2026-04-15
```

Run `process-running-tasks.py` and it routes each task to the right category file, marks completions, and updates due dates — no manual file editing required.

---

## Adapting It

This is the generic build. The connectors to my employer's internal systems
(goal tracking, doc sync, calendar/mail gateways) are deliberately not included
here — you'll want your own anyway:

- Add a goal-tracking fetch for whatever you use (Jira, Asana, a spreadsheet)
- Add a doc sync for Notion, Confluence, or Google Docs
- Point the calendar and mail steps at your own APIs

**Before you run anything:** copy `people.config.example.json` to
`people.config.json` and fill in your own team. That file is gitignored on
purpose — don't commit colleagues' names or addresses.

The core loop — process tasks → extract context → generate daily note — works with any tools.

---

## Related

- The daily note template and AI steering files that make this work are in the [QuickSuite StartDay starter pack](https://joshhirschland.com) *(coming soon)*

---

## License

MIT — use it, adapt it, make it yours.
