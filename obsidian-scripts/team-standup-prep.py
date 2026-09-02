#!/usr/bin/env python3
"""
Team Standup Prep Script
Prepares talking points and agenda for ACI-FS team standup meetings
"""

import json
import os
import sys
from datetime import datetime, timedelta
import re
from pathlib import Path

# Configuration
SCRIPT_DIR = Path(__file__).parent.parent.parent
OBSIDIAN_PATH = SCRIPT_DIR / "Obsidian"
MEETINGS_PATH = OBSIDIAN_PATH / "Meetings"
DAILY_NOTES_PATH = OBSIDIAN_PATH / "Daily Notes"

# Team roster and the vault folder holding their person pages.
#
# Real names are deliberately NOT checked in — they're other people's data.
# Create `people.config.json` next to this script (it's gitignored):
#
#   {
#     "people_folder": "People/My Team",
#     "direct_reports": ["Person One @alias", "Person Two @alias"]
#   }
PEOPLE_CONFIG = Path(
    os.environ.get("PEOPLE_CONFIG", Path(__file__).parent / "people.config.json")
)


def load_team():
    """Load the people folder and roster from config."""
    if PEOPLE_CONFIG.exists():
        with open(PEOPLE_CONFIG) as f:
            cfg = json.load(f)
        return (
            OBSIDIAN_PATH / cfg.get("people_folder", "People"),
            cfg.get("direct_reports", []),
        )
    print(
        f"⚠️  No roster found at {PEOPLE_CONFIG} — per-person sections will be empty.\n"
        "   See people.config.example.json to set one up.",
        file=sys.stderr,
    )
    return OBSIDIAN_PATH / "People", []


PEOPLE_PATH, DIRECT_REPORTS = load_team()

def find_latest_standup():
    """Find the most recent team standup notes"""
    standup_files = []
    # Search in month-based folders
    for month_folder in MEETINGS_PATH.glob("*/"):
        if month_folder.is_dir():
            for file in month_folder.glob("*Stand-Up.md"):
                standup_files.append(file)
    
    if standup_files:
        return max(standup_files, key=lambda f: f.stat().st_mtime)
    return None

def find_recent_1on1s(days_back=7):
    """Find 1:1 notes from the past week"""
    cutoff_date = datetime.now() - timedelta(days=days_back)
    recent_1on1s = []
    
    # Search in month-based folders
    for month_folder in MEETINGS_PATH.glob("*/"):
        if month_folder.is_dir():
            for file in month_folder.glob("*.md"):
                if file.stat().st_mtime > cutoff_date.timestamp():
                    content = file.read_text()
                    # Check if it mentions any direct reports
                    for report in DIRECT_REPORTS:
                        if report.split()[0] in content or report.split("@")[1].strip("]") in content:
                            recent_1on1s.append((file, report))
                            break
    
    return recent_1on1s

def extract_priorities_from_file(file_path):
    """Extract priorities and key points from a file"""
    content = file_path.read_text()
    priorities = []
    
    # Look for bullet points, priorities, decisions
    for line in content.split('\n'):
        if any(keyword in line.lower() for keyword in ['priority', 'decision', 'next step', 'action']):
            priorities.append(line.strip())
    
    return priorities

def get_todays_priorities():
    """Get today's priorities from Today's Priorities file"""
    priorities_file = OBSIDIAN_PATH / "Today's Priorities.md"
    if priorities_file.exists():
        return priorities_file.read_text()
    return ""

def generate_standup_agenda(announcements=None, custom_topics=None):
    """Generate standup agenda with talking points"""
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Find last standup
    last_standup = find_latest_standup()
    last_standup_date = last_standup.stem.split()[0] if last_standup else "Unknown"
    
    # Find recent 1:1s
    recent_1on1s = find_recent_1on1s()
    
    # Get current priorities
    current_priorities = get_todays_priorities()
    
    # Build agenda
    agenda = f"""# ACI-FS Team Standup - {today}

## 📋 Agenda

### 1. Celebrations 🎉

**Suggested:**
- [Add team wins from the past week]
- Product launches or milestones
- Individual achievements

---

### 2. Announcements 📢

"""
    
    if announcements:
        for announcement in announcements:
            agenda += f"**{announcement['title']}**\n{announcement['content']}\n\n"
    else:
        agenda += "- [Add announcements]\n\n"
    
    agenda += """---

### 3. Josh's Topics for Discussion 💬

"""
    
    if custom_topics:
        for topic in custom_topics:
            agenda += f"- {topic}\n"
    else:
        agenda += "- [Add topics]\n"
    
    agenda += """

---

### 4. Round Robin - Top Priorities This Week 🎯

**Format:** Each person shares 1-3 top priorities + anything else team should know

"""
    
    # Add section for each direct report
    for report in DIRECT_REPORTS:
        name = report.split("@")[0].strip()
        agenda += f"**{name}:**\n- \n\n"
    
    agenda += """**Josh:**
- 

---

### 5. What's Not Working / Current Blockers 🚧

**Discussion points:**
- Are there any blockers preventing progress?
- What support does the team need?
- Any dependencies or coordination issues?

---

### 6. Ad Hoc Topics & Open Q&A 💬

**Open floor for:**
- Questions
- Clarifications
- Quick discussions
- Coordination needs

---

## 📝 Notes from Last Standup ({last_standup_date})

"""
    
    if last_standup:
        last_content = last_standup.read_text()
        # Extract key decisions or action items
        agenda += "**Key points:**\n"
        for line in last_content.split('\n'):
            if 'decision' in line.lower() or 'next step' in line.lower():
                agenda += f"- {line.strip()}\n"
    
    agenda += f"""

---

## 🔍 Context from Recent 1:1s

"""
    
    if recent_1on1s:
        for file, report in recent_1on1s:
            name = report.split("@")[0].strip()
            agenda += f"**{name}:** {file.name}\n"
    else:
        agenda += "No recent 1:1 notes found in past week.\n"
    
    agenda += """

---

## 📌 Josh's Current Focus

"""
    
    # Extract Josh's priorities from Today's Priorities
    if "Must Do" in current_priorities:
        must_do_section = current_priorities.split("Must Do")[1].split("##")[0]
        agenda += must_do_section.strip()[:500] + "...\n"
    
    agenda += """

---

## ✅ Action Items from This Standup

- [ ] 
- [ ] 
- [ ] 

"""
    
    return agenda

def main():
    """Main execution"""
    # Parse command line arguments for custom topics
    custom_topics = []
    if len(sys.argv) > 1:
        # Topics passed as command line arguments
        custom_topics = sys.argv[1:]
    
    # Custom announcements for today
    announcements = None  # Can be set if needed
    
    # Generate agenda
    agenda = generate_standup_agenda(announcements, custom_topics)
    
    # Save to file
    today_date = datetime.now()
    year_month = today_date.strftime('%Y-%m')
    month_folder = MEETINGS_PATH / year_month
    month_folder.mkdir(exist_ok=True)
    
    output_file = month_folder / f"{today_date.strftime('%Y-%m-%d')} Stand-Up.md"
    output_file.write_text(agenda)
    
    print(f"✅ Team standup agenda created: {output_file}")
    print(f"\n📋 Preview:\n")
    print(agenda[:1000] + "...\n")
    print(f"\n💡 Full agenda saved to: {output_file}")

if __name__ == "__main__":
    main()
