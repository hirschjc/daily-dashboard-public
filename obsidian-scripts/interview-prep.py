#!/usr/bin/env python3
"""
Bar Raiser Interview Prep Generator
Creates interview prep document from calendar event
"""

import sys
import json
from pathlib import Path
from datetime import datetime, date

OBSIDIAN_ROOT = Path.home() / "Downloads/Obsidian"
INTERVIEWS_DIR = OBSIDIAN_ROOT / "Interviews"
CALENDAR_CACHE = OBSIDIAN_ROOT / ".cache" / "calendar_export.json"


def extract_candidate_name(title: str) -> str:
    """Extract candidate name from interview title"""
    import re
    
    # Try pattern: "- Name" or ": Name"
    match = re.search(r'[-:]\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)', title)
    if match:
        name = match.group(1).strip()
        if name.lower() not in ['bar raiser', 'interview', 'loop']:
            return name
    
    # Fallback
    return title.split('-')[0].strip()


def find_interview_event(candidate_name: str, target_date: date) -> dict:
    """Find interview event in calendar for candidate"""
    if not CALENDAR_CACHE.exists():
        return None
    
    try:
        with open(CALENDAR_CACHE, 'r') as f:
            calendar_data = json.load(f)
        
        for event in calendar_data.get('value', []):
            title = event.get('subject', '')
            
            # Check if this is a bar raiser interview
            if 'bar raiser' in title.lower() or 'BR interview' in title.lower():
                # Check if candidate name matches
                event_candidate = extract_candidate_name(title)
                if candidate_name.lower() in event_candidate.lower():
                    # Check if date matches
                    start_str = event.get('start', {}).get('dateTime', '')
                    if start_str:
                        event_date = datetime.fromisoformat(start_str.replace('Z', '+00:00')).date()
                        if event_date == target_date:
                            return event
        
        return None
    except Exception as e:
        print(f"Error reading calendar: {e}")
        return None


def generate_prep_document(candidate_name: str, interview_date: date, event: dict = None) -> Path:
    """Generate interview prep document"""
    
    # Ensure directory exists
    INTERVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    
    # Create filename
    date_str = interview_date.strftime('%Y-%m-%d')
    safe_name = candidate_name.replace(' ', '_')
    filename = f"{date_str}_Interview_Prep_{safe_name}.md"
    filepath = INTERVIEWS_DIR / filename
    
    # Extract event details
    interview_time = "TBD"
    location = "TBD"
    attendees = []
    
    if event:
        start_str = event.get('start', {}).get('dateTime', '')
        if start_str:
            interview_time = datetime.fromisoformat(start_str.replace('Z', '+00:00')).strftime('%I:%M %p')
        
        location = event.get('location', {}).get('displayName', 'TBD')
        attendees = [a.get('emailAddress', {}).get('name', '') for a in event.get('attendees', [])]
    
    # Generate document content
    content = f"""---
candidate: {candidate_name}
interview_date: {date_str}
interview_time: {interview_time}
type: Bar Raiser Interview Prep
status: In Progress
---

# Bar Raiser Interview Prep: {candidate_name}

**Interview Date:** {interview_date.strftime('%A, %B %d, %Y')}  
**Time:** {interview_time}  
**Location:** {location}

## Pre-Interview Checklist

- [ ] Review candidate resume
- [ ] Review pre-brief document
- [ ] Prepare behavioral questions
- [ ] Review Amazon Leadership Principles
- [ ] Test video/audio setup
- [ ] Review interview schedule

## Interview Panel

"""
    
    if attendees:
        for attendee in attendees:
            content += f"- {attendee}\n"
    else:
        content += "- (Check calendar for panel members)\n"
    
    content += """
## Key Focus Areas

### Leadership Principles to Assess
1. 
2. 
3. 

### Behavioral Questions Prepared
1. **Question:** 
   - **Follow-ups:** 
   - **LP Focus:** 

2. **Question:** 
   - **Follow-ups:** 
   - **LP Focus:** 

3. **Question:** 
   - **Follow-ups:** 
   - **LP Focus:** 

## Candidate Background

### Resume Highlights
- 

### Key Experience
- 

### Questions to Explore
- 

## Notes from Pre-Brief

### Strengths Identified
- 

### Areas to Probe
- 

### Panel Coordination
- 

## Interview Strategy

### Time Allocation
- Introduction: 5 min
- Questions: 40 min
- Candidate questions: 10 min
- Wrap-up: 5 min

### Key Observations to Note
- 
- 
- 

## Post-Interview Actions

- [ ] Complete interview summary immediately after
- [ ] Submit feedback in system
- [ ] Prepare for debrief meeting

---

**Created:** {datetime.now().strftime('%Y-%m-%d %H:%M')}
"""
    
    # Write document
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return filepath


def main():
    """Main execution"""
    if len(sys.argv) < 3:
        print("Usage: interview-prep.py <candidate_name> <interview_date_YYYY-MM-DD>")
        sys.exit(1)
    
    candidate_name = sys.argv[1]
    interview_date_str = sys.argv[2]
    
    try:
        interview_date = datetime.strptime(interview_date_str, '%Y-%m-%d').date()
    except ValueError:
        print(f"Invalid date format: {interview_date_str}. Use YYYY-MM-DD")
        sys.exit(1)
    
    # Find event in calendar
    event = find_interview_event(candidate_name, interview_date)
    
    # Generate prep document
    filepath = generate_prep_document(candidate_name, interview_date, event)
    
    print(f"✅ Interview prep document created:")
    print(f"   {filepath}")
    print()
    print(f"📝 Open in Obsidian: obsidian://open?vault=Obsidian&file={filepath.relative_to(OBSIDIAN_ROOT)}")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
