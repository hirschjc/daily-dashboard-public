#!/usr/bin/env python3
"""
Manager 1:1 Prep Script
Prepares talking points and agenda for your 1:1 with your manager.

Set MANAGER_NAME / MANAGER_LINK below (or via env vars) to your own manager.
Topics for a given day go in the `custom_topics` list in main().
"""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Configuration
SCRIPT_DIR = Path(__file__).parent.parent.parent
OBSIDIAN_PATH = SCRIPT_DIR / "Obsidian"
MEETINGS_PATH = OBSIDIAN_PATH / "Meetings and Events"
DAILY_NOTES_PATH = OBSIDIAN_PATH / "Daily Notes"
PRIORITIES_FILE = OBSIDIAN_PATH / "Today's Priorities.md"

# Who this 1:1 is with. Keep real names out of the repo — set these via env.
MANAGER_NAME = os.environ.get("MANAGER_NAME", "My Manager")
MANAGER_LINK = os.environ.get("MANAGER_LINK", "People/My Manager")
MANAGER_SLUG = MANAGER_NAME.lower().replace(" ", "-")
YOUR_NAME = os.environ.get("YOUR_NAME", "Me")

def find_latest_manager_1on1():
    """Find the most recent manager 1:1 notes"""
    manager_files = []
    # Search in month-based folders
    for month_folder in MEETINGS_PATH.glob("*/"):
        if month_folder.is_dir():
            for file in month_folder.glob(f"*{MANAGER_NAME} 1-1.md"):
                manager_files.append(file)
    
    if manager_files:
        return max(manager_files, key=lambda f: f.stat().st_mtime)
    return None

def find_recent_manager_meetings(days_back=14):
    """Find recent meetings with the manager"""
    cutoff_date = datetime.now() - timedelta(days=days_back)
    recent_meetings = []
    
    # Search in month-based folders
    for month_folder in MEETINGS_PATH.glob("*/"):
        if month_folder.is_dir():
            for file in month_folder.glob("*.md"):
                if file.stat().st_mtime > cutoff_date.timestamp():
                    content = file.read_text()
                    if MANAGER_NAME.lower() in content.lower():
                        recent_meetings.append(file)
    
    return sorted(recent_meetings, key=lambda f: f.stat().st_mtime, reverse=True)

def extract_action_items(file_path):
    """Extract action items from meeting notes"""
    content = file_path.read_text()
    action_items = []
    
    in_action_section = False
    for line in content.split('\n'):
        if '## Action Items' in line or f'### {YOUR_NAME}' in line:
            in_action_section = True
            continue
        if in_action_section and line.strip().startswith('- ['):
            action_items.append(line.strip())
        if in_action_section and line.startswith('##') and 'Action' not in line:
            break
    
    return action_items

def get_current_priorities():
    """Get your current priorities"""
    if PRIORITIES_FILE.exists():
        return PRIORITIES_FILE.read_text()
    return ""

def generate_1on1_agenda(custom_topics=None):
    """Generate 1:1 agenda with talking points"""
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Find last 1:1
    last_1on1 = find_latest_manager_1on1()
    last_1on1_date = last_1on1.stem.split()[0] if last_1on1 else "Unknown"
    
    # Find recent meetings
    recent_meetings = find_recent_manager_meetings()
    
    # Get current priorities
    current_priorities = get_current_priorities()
    
    # Build agenda
    agenda = f"""# {MANAGER_NAME} 1:1 - {today}

**Date:** {datetime.now().strftime("%Y-%m-%d")}
**Time:** [Check calendar]
**Duration:** 60 minutes (flexible based on availability)
**Attendees:** {YOUR_NAME}, [[{MANAGER_LINK}]]

---

## 📋 Agenda Overview

**Standard Topics:**
1. Upcoming docs we're preparing
2. Escalations where I need support
3. Updates on pending priorities
4. Team updates
5. Administrative items

---

## 🔥 Priority Topics for Today

"""
    
    if custom_topics:
        for i, topic in enumerate(custom_topics, 1):
            agenda += f"### {i}. {topic['title']}\n\n{topic['content']}\n\n"
    else:
        agenda += "### 1. [Add priority topics]\n\n"
    
    agenda += """---

## 📝 Follow-ups from Last 1:1 ({last_1on1_date})

""".format(last_1on1_date=last_1on1_date)
    
    if last_1on1:
        action_items = extract_action_items(last_1on1)
        if action_items:
            agenda += "**Outstanding action items:**\n"
            for item in action_items[:10]:  # Limit to 10 items
                if '[ ]' in item:  # Only incomplete items
                    agenda += f"{item}\n"
        else:
            agenda += "No outstanding action items found.\n"
    else:
        agenda += "No previous 1:1 notes found.\n"
    
    agenda += f"""

---

## 🔍 Context from Recent Meetings

"""
    
    if recent_meetings:
        agenda += "**Recent meetings with your manager:**\n"
        for meeting in recent_meetings[:5]:  # Show up to 5 recent meetings
            agenda += f"- {meeting.name}\n"
    else:
        agenda += "No recent meetings found in past 2 weeks.\n"
    
    agenda += """

---

## 📌 {YOUR_NAME}'s Current Focus

"""
    
    # Extract top priorities from Today's Priorities
    if "Must Do" in current_priorities:
        must_do_section = current_priorities.split("Must Do")[1].split("##")[0]
        agenda += must_do_section.strip()[:800] + "...\n"
    else:
        agenda += "[Current priorities not found]\n"
    
    agenda += """

---

## 💬 Discussion Topics

### Docs in Progress
- [List any docs being prepared]

### Escalations Needed
- [Any issues requiring your manager's support]

### Team Updates
- [Updates on direct reports or team initiatives]

### Administrative
- [Budget, hiring, travel, etc.]

---

## ✅ Action Items from This 1:1

### [[{MANAGER_LINK}]]
- [ ] 

### {YOUR_NAME}
- [ ] 

---

## 📅 Next Steps

- [ ] Send summary email within 24 hours
- [ ] Update relevant project pages with decisions
- [ ] Follow up on action items

---

**Tags:** #meeting #1-1
**Related:** [[{MANAGER_LINK}]]

"""
    
    return agenda

def main():
    """Main execution"""
    # Topics for today's 1:1.
    #
    # These are examples showing the expected shape — replace them with your own
    # before each meeting, or load them from a file / your notes. Keep anything
    # confidential out of version control.
    custom_topics = [
        {
            "title": "Example: a decision you need from your manager",
            "content": """**Context:** One or two lines of background.

**Discussion points:**
- What changed, and what it affects
- The options you see
- Your recommendation

**Questions for your manager:**
- Which option do you prefer, and why?
- Anything I'm not seeing?"""
        },
        {
            "title": "Example: a status item with an ask attached",
            "content": """**Status:** Where this stands right now.

**Key updates:**
- Update one
- Update two

**Ask your manager:**
- Priority order?
- Any context needed before I finalize?"""
        },
    ]

    # Generate agenda
    agenda = generate_1on1_agenda(custom_topics)
    
    # Save to file
    today_date = datetime.now()
    year_month = today_date.strftime('%Y-%m')
    month_folder = MEETINGS_PATH / year_month
    month_folder.mkdir(exist_ok=True)
    
    output_file = month_folder / f"{today_date.strftime('%Y-%m-%d')} {MANAGER_NAME} 1-1.md"
    output_file.write_text(agenda)
    
    print(f"✅ {MANAGER_NAME} 1:1 agenda created: {output_file}")
    print(f"\n📋 Preview:\n")
    print(agenda[:1500] + "...\n")
    print(f"\n💡 Full agenda saved to: {output_file}")

if __name__ == "__main__":
    main()
