# Obsidian Scripts

**Last Updated:** 2026-02-11

## Active Scripts

### Core Workflow
- **startday.py** - Daily prep orchestration (runs pre-Kiro tasks)
- **process-running-tasks.py** - Task operations (Add/Update/Complete via Running Tasks feed)
- **daily-prep-checklist.py** - Validates daily prep completion

### Meeting Prep
- **team-standup-prep.py** - Generates team standup agendas
- **manager-1on1-prep.py** - Generates manager 1:1 agendas (set `MANAGER_NAME`)

### Import/Sync
- **import-email.py** - Converts .eml files to markdown
- **import-email.sh** - Wrapper for import-email.py

## Usage

### Daily Prep
```bash
python3 startday.py
# Then in Kiro: "kick off my daily prep"
```

### Task Management
Use `Obsidian/Running tasks to feed Kiro.md`:
```markdown
Add Task: Task description (category)
Update Task: Task description - add date 📅 2026-02-15
Complete Task: Task description
```

Then run:
```bash
python3 process-running-tasks.py
```

### Meeting Prep
```bash
python3 team-standup-prep.py
python3 manager-1on1-prep.py
```

## Recently Removed (2026-02-11)

These scripts were deleted as obsolete:
- **add-task.sh** - Replaced by process-running-tasks.py
- **complete-task.sh** - Replaced by process-running-tasks.py
- **search-tasks.sh** - Referenced old file structure
- **show-priorities.sh** - Referenced old file structure

All functionality is now in process-running-tasks.py which works with the current task file structure.
