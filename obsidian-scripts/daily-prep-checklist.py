#!/usr/bin/env python3
"""
Daily Prep Checklist - Ensures all steps are completed
Run this to verify daily prep workflow completion
"""

import os
import sys
from pathlib import Path
from datetime import datetime, timedelta

# Configuration
SCRIPT_DIR = Path(__file__).parent.parent
OBSIDIAN_PATH = SCRIPT_DIR.parent / "Obsidian"
DAILY_NOTES_DIR = OBSIDIAN_PATH / "Daily Notes"
MEETINGS_DIR = OBSIDIAN_PATH / "Meetings and Events"

def check_calendar_export():
    """Check if calendar export file exists and is recent"""
    calendar_file = DAILY_NOTES_DIR / "Calendar for current week Export from Outlook.md"
    if not calendar_file.exists():
        return False, "Calendar export file not found"
    
    # Check if file was modified in last 7 days
    mtime = datetime.fromtimestamp(calendar_file.stat().st_mtime)
    if datetime.now() - mtime > timedelta(days=7):
        return False, f"Calendar export is old (last updated {mtime.strftime('%Y-%m-%d')})"
    
    return True, "Calendar export found and recent"

def check_recent_standup():
    """Check if recent standup notes exist"""
    if not MEETINGS_DIR.exists():
        return False, "Meetings directory not found"
    
    # Find most recent standup in month-based folders
    standups = []
    for month_folder in MEETINGS_DIR.glob("*/"):
        if month_folder.is_dir():
            standups.extend(month_folder.glob("*Stand-Up.md"))
    
    standups = sorted(standups, reverse=True)
    if not standups:
        return False, "No standup notes found"
    
    most_recent = standups[0]
    # Extract date from filename
    date_str = most_recent.stem.split()[0]
    try:
        standup_date = datetime.strptime(date_str, "%Y-%m-%d")
        days_old = (datetime.now() - standup_date).days
        if days_old > 7:
            return False, f"Most recent standup is {days_old} days old ({date_str})"
        return True, f"Recent standup found ({date_str})"
    except:
        return False, "Could not parse standup date"

def check_daily_note_exists(target_date):
    """Check if daily note exists for target date"""
    date_str = target_date.strftime("%Y-%m-%d")
    daily_note = DAILY_NOTES_DIR / f"{date_str}.md"
    
    if not daily_note.exists():
        return False, f"Daily note not found for {date_str}"
    
    # Check if it has required sections
    with open(daily_note, 'r', encoding='utf-8') as f:
        content = f.read()
    
    required_sections = [
        "## 📅 Today's Schedule",
        "## 🎯 Must Do Today",
        "## 👥 Team Priorities This Week",
        "## ✅ Done Today"
    ]
    
    missing = [s for s in required_sections if s not in content]
    if missing:
        return False, f"Missing sections: {', '.join(missing)}"
    
    return True, f"Daily note complete for {date_str}"

def check_recent_meetings():
    """Check if recent meeting notes have been reviewed"""
    if not MEETINGS_DIR.exists():
        return False, "Meetings directory not found"
    
    # Find meetings from last 2 weekdays in month-based folders
    cutoff = datetime.now() - timedelta(days=3)  # Account for weekends
    recent_meetings = []
    
    for month_folder in MEETINGS_DIR.glob("*/"):
        if month_folder.is_dir():
            for meeting_file in month_folder.glob("2026-*.md"):
                try:
                    date_str = meeting_file.stem.split()[0]
                    meeting_date = datetime.strptime(date_str, "%Y-%m-%d")
                    if meeting_date >= cutoff:
                        recent_meetings.append(meeting_file.name)
                except:
                    continue
    
    if not recent_meetings:
        return True, "No recent meetings to review"
    
    return True, f"Found {len(recent_meetings)} recent meetings"

def run_checklist(target_date=None):
    """Run the complete daily prep checklist"""
    if target_date is None:
        target_date = datetime.now()
    
    print(f"\n{'='*60}")
    print(f"Daily Prep Checklist for {target_date.strftime('%A, %B %d, %Y')}")
    print(f"{'='*60}\n")
    
    checks = [
        ("1. Calendar Export", check_calendar_export),
        ("2. Recent Standup Notes", check_recent_standup),
        ("3. Recent Meeting Notes", check_recent_meetings),
        ("4. Daily Note Generated", lambda: check_daily_note_exists(target_date)),
    ]
    
    results = []
    all_passed = True
    
    for name, check_func in checks:
        try:
            passed, message = check_func()
            status = "✅" if passed else "❌"
            print(f"{status} {name}")
            print(f"   {message}\n")
            results.append((name, passed, message))
            if not passed:
                all_passed = False
        except Exception as e:
            print(f"❌ {name}")
            print(f"   Error: {str(e)}\n")
            results.append((name, False, str(e)))
            all_passed = False
    
    print(f"{'='*60}")
    if all_passed:
        print("✅ All checks passed! Daily prep is complete.")
    else:
        print("❌ Some checks failed. Review the items above.")
        print("\nNext steps:")
        for name, passed, message in results:
            if not passed:
                print(f"  - Fix: {name}")
    print(f"{'='*60}\n")
    
    return 0 if all_passed else 1

def main():
    """Main execution"""
    # Check if date argument provided
    target_date = None
    if len(sys.argv) > 1:
        try:
            target_date = datetime.strptime(sys.argv[1], "%Y-%m-%d")
        except:
            print(f"Invalid date format. Use YYYY-MM-DD")
            return 1
    
    return run_checklist(target_date)

if __name__ == "__main__":
    sys.exit(main())
