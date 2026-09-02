# Daily Dashboard

A personal productivity system built on [Electron](https://www.electronjs.org/) + [Obsidian](https://obsidian.md/) that turns a plain markdown vault into an interactive daily command center.

---

## Why I Built This

I'm a product manager with ADHD. I have hundreds of tasks across a dozen categories, a calendar packed with meetings, and a constant need to know: *what should I actually be doing right now?*

Standard to-do apps didn't work for me. They either required too much manual maintenance, didn't surface the right things at the right time, or lived in a separate context from where I was already working.

So I built this instead.

The core idea: **Obsidian is the source of truth** (plain markdown files, fully portable, no lock-in), and this Electron app is a live, interactive window into that vault — with scoring, filtering, inline editing, and one-click task completion.

---

## What It Does

### Dashboard (Electron App)

A local desktop app (`dashboard.html` + `main.js`) with six tabs:

| Tab | What it does |
|-----|-------------|
| **Full Note** | Renders today's daily note as formatted HTML, with a 4-week upcoming task calendar at the bottom |
| **Today's Tasks** | Scored, filtered, editable task table — the main daily interface |
| **Running Tasks** | Natural language task capture: type anything, hit Process, tasks route themselves to the right file |
| **Scratch Pad** | Freeform text editor for quick capture |
| **Random-obulator** | Spinning wheel for random team member selection (useful for standups) |
| **Voice Note** | Record → transcribe → save to Obsidian meeting notes |

### Today's Tasks Tab (the main feature)

- **Automatic scoring**: Tasks are ranked by urgency (🔥), due date, category weight, and assignee
- **Quick Wins strip**: Tasks that start with action verbs and have no assignee float to the top as one-click cards
- **Inline editing**: Click any cell to edit task text, due date, assignee, urgency, or project link — saves directly to the markdown source file
- **Waiting / Paused section**: Tasks marked `[x]` (waiting on someone) are separated into a collapsible section with Done + Unpause buttons
- **Filters**: Search, urgency, assignee, project, and paused state filters
- **Done button**: Marks a task complete — deletes it from the source file and appends it to today's daily note's "Done Today" section

### StartDay Automation

A Python script (`obsidian-scripts/startday.py`) that runs before opening Kiro each morning:

- Processes the "running tasks" feed (natural language → categorized tasks)
- Checks for new documents to convert (`.docx` → markdown via pandoc)
- Writes marker files that trigger Kiro to fetch calendar, email, and goal data
- Extracts context from yesterday's daily note

---

## How It Works

### Task Format

Tasks live in plain markdown files in an Obsidian vault:

```markdown
- [ ] Review the proposal 🔥 👤 [[Person Name @alias]] 📅 2026-04-10
- [x] Waiting on budget approval ⏸️ Awaiting [[Finance @finteam]]
- [ ] Send follow-up email ⚡
```

- `[ ]` = active task
- `[x]` = waiting/paused (NOT completed — this is intentional)
- `🔥` = urgent
- `⚡` = quick win
- `👤` = assignee
- `📅` = due date
- `⏸️` = paused marker
- `✅` = completed (appears in "Done Today" section of daily note)

### Scoring Algorithm

Each task gets a score based on:
- Category weight (Recruiting = 10, Strategic Planning = 9, ... Backlog = 1)
- Urgency flag (+20 for 🔥, +10 for ⏰, -10 for 🦥)
- Due date proximity (+40 overdue, +30 today, +20 within 3 days, +10 within 7 days)
- Assignee importance (configurable per person)

### File Structure

```
vault/
  Daily Notes/          ← one .md file per day
  To-Dos/
    Strategic Planning.md
    Recruiting & Hiring.md
    Admin.md
    ... (11 category files)
  Projects/             ← project pages with linked tasks
  People/               ← one page per person with context
  Meetings/             ← meeting notes
```

---

## Setup

### Prerequisites

- [Node.js](https://nodejs.org/) 18+
- [Electron](https://www.electronjs.org/) (installed via `npm install`)
- [Obsidian](https://obsidian.md/) with a vault
- Python 3.9+ (for StartDay scripts)

### Install

```bash
git clone https://github.com/hirschjc/daily-dashboard-public.git
cd daily-dashboard-public
npm install
```

### Configure

1. Copy `.env.example` to `.env`
2. Set `OBSIDIAN_PATH` to your vault location
3. Update `OBSIDIAN_PATH` in `main.js` (line ~15) to match your vault path

### Run

```bash
npm start
# or double-click LAUNCH_DASHBOARD.command on macOS
```

---

## Architecture

```
dashboard.html      ← Electron renderer process (all UI)
main.js             ← Electron main process (file I/O, IPC handlers)
tasks-logic.js      ← Pure scoring/transform logic (no DOM, testable)
todays-tasks.js     ← Legacy task renderer (partially superseded)

obsidian-scripts/
  startday.py           ← Morning automation entry point
  process-running-tasks.py  ← NL → task file processor
  write_obsidian_note.py    ← Obsidian file write helper
  transcribe-audio.py       ← Voice note transcription
  ... (other helpers)
```

The renderer and main process communicate via Electron IPC. All file operations happen in `main.js` — the renderer never touches the filesystem directly.

Key IPC handlers:
- `load-tasks` — reads all To-Do files, scores and returns tasks
- `complete-task-atomic` — deletes task from source file, appends to Done Today
- `toggle-paused` — toggles `[x]`/`[ ]` and `⏸️` marker
- `update-task-field` — inline edit for any task field
- `process-running-tasks` — runs the NL task processor

---

## Customization

The scoring weights, category names, and task file list are all in `tasks-logic.js` and `main.js`. The system is designed to be adapted — the markdown format is intentionally simple so you can change the structure without breaking anything.

---

## Status

**v1.0.0** — First stable release (April 2026). All core features working.

This is a personal tool, not a polished product. It works well for my specific workflow. Your mileage may vary, but the core ideas (Obsidian as source of truth, scored task surfacing, inline editing, atomic completion) are solid and worth stealing.

---

## License

MIT
