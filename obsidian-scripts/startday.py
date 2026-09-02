#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
StartDay Script - Automated Daily Prep Workflow

Runs pre-AI-assistant tasks each morning:
  1. Process the running tasks feed (natural language → categorized tasks)
  2. Check for new documents to convert (.docx → markdown via pandoc)
  3. Write marker files that trigger the AI assistant to fetch calendar/email/goals
  4. Extract context from yesterday's daily note

Configure OBSIDIAN_PATH below to point to your Obsidian vault.
"""

import os
import sys
import subprocess
from datetime import datetime, timedelta
from pathlib import Path

# Ensure UTF-8 encoding for stdout
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

# ── Configuration ─────────────────────────────────────────────────────────────
# Update these paths to match your setup
OBSIDIAN_PATH = Path.home() / "Documents" / "ObsidianVault"   # ← your vault
SCRIPT_DIR = Path(__file__).parent

# Subdirectory where your task feed script lives (if any)
TASK_FEED_SCRIPT = OBSIDIAN_PATH / ".scripts" / "process-task-feed.py"

# Optional: directory of .docx files to auto-convert to markdown
PRESENTATIONS_DIR = Path.home() / "Documents" / "Presentations"
MICROSOFT_FILES_DIR = PRESENTATIONS_DIR / "Microsoft Files"
MARKDOWN_FILES_DIR = PRESENTATIONS_DIR / "Markdown Files"
CONVERSION_TRACKER = SCRIPT_DIR.parent / ".converted_docs_tracker"
# ─────────────────────────────────────────────────────────────────────────────


def print_header(text):
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}\n")


def run_command(cmd, description, required=True):
    """Run a subprocess command with error handling."""
    print(f"▶️  {description}...")
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, encoding='utf-8', timeout=60
        )
        if result.returncode == 0:
            print(f"✅ {description} - Complete")
            if result.stdout.strip():
                print(result.stdout)
            return True
        else:
            print(f"⚠️  {description} - Failed")
            if result.stderr:
                print(f"Error: {result.stderr}")
            return not required
    except subprocess.TimeoutExpired:
        print(f"⏱️  {description} - Timeout")
        return not required
    except Exception as e:
        print(f"❌ {description} - Error: {e}")
        return not required


def convert_new_documents():
    """Convert new .docx files to markdown using pandoc."""
    print("▶️  Checking for new presentation documents...")

    if not MICROSOFT_FILES_DIR.exists():
        print("⚠️  Microsoft Files directory not found — skipping")
        return True

    MARKDOWN_FILES_DIR.mkdir(parents=True, exist_ok=True)

    # Load conversion tracker (avoid re-converting)
    converted_docs = set()
    if CONVERSION_TRACKER.exists():
        try:
            converted_docs = set(
                line.strip() for line in CONVERSION_TRACKER.read_text().splitlines() if line.strip()
            )
        except Exception as e:
            print(f"⚠️  Could not read conversion tracker: {e}")

    new_conversions = []
    for ext in ['.docx', '.doc']:
        for doc_file in MICROSOFT_FILES_DIR.glob(f'*{ext}'):
            if doc_file.name.startswith('~') or doc_file.name in converted_docs:
                continue
            md_path = MARKDOWN_FILES_DIR / (doc_file.stem + '_converted.md')
            try:
                result = subprocess.run(
                    ['pandoc', str(doc_file), '-t', 'markdown', '-o', str(md_path)],
                    capture_output=True, text=True, timeout=30
                )
                if result.returncode == 0:
                    print(f"✅ Converted: {doc_file.name}")
                    new_conversions.append(doc_file.name)
                else:
                    print(f"⚠️  Failed to convert: {doc_file.name}")
            except Exception as e:
                print(f"❌ Error converting {doc_file.name}: {e}")

    if new_conversions:
        with open(CONVERSION_TRACKER, 'a') as f:
            for name in new_conversions:
                f.write(f"{name}\n")
        print(f"\n📝 Converted {len(new_conversions)} new document(s)")
    else:
        print("✅ No new documents to convert")

    return True


def write_goals_fetch_marker():
    """Write a marker file so the AI assistant knows to refresh goal data today.

    Fetch cadence:
      - Every Monday (weekly refresh)
      - Every day during week 3 of the month (days 15–21)

    Adapt this to whatever goal-tracking system you use.
    """
    print("▶️  Checking goal fetch cadence...")

    today = datetime.now()
    is_monday = today.weekday() == 0
    is_week_3 = 15 <= today.day <= 21
    fetch_needed = is_monday or is_week_3

    if fetch_needed:
        marker_file = OBSIDIAN_PATH / ".cache" / "goals_fetch_requested.txt"
        marker_file.parent.mkdir(parents=True, exist_ok=True)
        marker_file.write_text(
            f"Requested at: {today.isoformat()}\n"
            f"Reason: {'week-3 monthly update' if is_week_3 else 'Monday weekly refresh'}\n"
        )
        print("✅ Goals fetch marker written — AI assistant will fetch during daily prep")
    else:
        goals_file = OBSIDIAN_PATH / "Goals.md"
        if goals_file.exists():
            days_since = (today - datetime.fromtimestamp(goals_file.stat().st_mtime)).days
            print(f"✅ Goals last fetched {days_since} day(s) ago — no fetch needed today")
        else:
            print("✅ No goals fetch needed today")

    return True


def extract_context_from_recent_note():
    """Extract context from the most recent daily note.

    This is a hook for any post-processing you want to do on yesterday's note
    (e.g., updating people pages, project pages, carry-forward tasks).
    Implement context_extractor.py in your vault's .scripts/ directory.
    """
    sys.path.insert(0, str(OBSIDIAN_PATH / ".scripts"))
    try:
        from context_extractor import process_daily_note
        from datetime import date

        for days_back in range(2):
            note_date = date.today() - timedelta(days=days_back)
            note_path = OBSIDIAN_PATH / "Daily Notes" / f"{note_date.strftime('%Y-%m-%d')}.md"
            if note_path.exists():
                print(f"▶️  Processing {note_path.name}...")
                results = process_daily_note(note_path)
                print(f"✅ Context extraction complete:")
                print(f"   • {results.get('people', 0)} people pages updated")
                print(f"   • {results.get('projects', 0)} project pages updated")
                print(f"   • {results.get('tasks', 0)} project task lists updated")
                return True

        print("ℹ️  No recent daily note found to process")
        return True
    except ImportError:
        print("ℹ️  context_extractor.py not found — skipping context extraction")
        return True
    except Exception as e:
        print(f"⚠️  Context extraction error: {e}")
        return True


def main():
    print_header("StartDay - Daily Prep Automation")
    print(f"📅 Date: {datetime.now().strftime('%A, %B %d, %Y')}")
    print(f"🕐 Time: {datetime.now().strftime('%I:%M %p')}")

    print_header("Step 1: Process Running Tasks Feed")
    if TASK_FEED_SCRIPT.exists():
        run_command(["python3", str(TASK_FEED_SCRIPT)], "Processing task feed", required=False)
    else:
        print(f"ℹ️  Task feed script not found at {TASK_FEED_SCRIPT} — skipping")

    print_header("Step 2: Convert New Documents")
    convert_new_documents()

    print_header("Step 3: Check Goal Fetch Cadence")
    write_goals_fetch_marker()

    print_header("Step 4: Extract Context from Recent Note")
    extract_context_from_recent_note()

    print_header("Ready!")
    print("✅ Pre-flight checks complete")
    print("\n📋 Next steps:")
    print("   1. Open your AI assistant (Kiro, Claude, etc.)")
    print("   2. Say: 'Run my daily prep'")
    print("\n💡 The AI assistant will:")
    print("   • Fetch today's calendar and recent emails")
    print("   • Pull priorities from your task files")
    print("   • Generate today's daily note")
    print(f"\n🗂️  Vault location: {OBSIDIAN_PATH}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
