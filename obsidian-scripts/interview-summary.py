#!/usr/bin/env python3
"""
Bar Raiser Interview Summary Generator
Creates draft interview feedback document after interview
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


def find_interview_event(candidate_name: str, interview_date: date) -> dict:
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
                        if event_date == interview_date:
                            return event
        
        return None
    except Exception as e:
        print(f"Error reading calendar: {e}")
        return None


def generate_summary_document(candidate_name: str, interview_date: date, event: dict = None) -> Path:
    """Generate draft interview feedback document"""
    
    # Ensure directory exists
    INTERVIEWS_DIR.mkdir(parents=True, exist_ok=True)
    
    # Create filename
    date_str = interview_date.strftime('%Y-%m-%d')
    safe_name = candidate_name.replace(' ', '_')
    filename = f"{date_str}_Interview_Feedback_{safe_name}.md"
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
type: Bar Raiser Interview Feedback
status: Draft
target_level: [FILL IN: L4/L5/L6/L7/L8]
---

# Bar Raiser Interview Feedback: {candidate_name}

**Interview Date:** {interview_date.strftime('%A, %B %d, %Y')}  
**Time:** {interview_time}  
**Location:** {location}  
**Target Level:** [FILL IN]  
**Role:** [FILL IN]

## Summary

[FILL IN: 3-4 sentences covering:
- Which Leadership Principles were assessed
- Overall quality of responses (strong/decent/disappointing)
- Key observations about candidate's examples
- Any notable concerns or yellow flags]

---

## Leadership Principle Assessments

### [Leadership Principle 1]
**[Strength/Mixed/Weakness]**

- **Question asked**: [Brief description]
- **Situation summary**: [One sentence context]
- **Actions taken**: [2-3 sentences on what candidate did]
- **Results**: [One sentence on outcomes]
- **Follow-up insights**: [What you learned from probing]
- **Assessment**: [Strong/solid/weak example and why]
- **Level calibration**: [Above-scope/at-scope/below-scope for target level]

### [Leadership Principle 2]
**[Strength/Mixed/Weakness]**

- **Question asked**: [Brief description]
- **Situation summary**: [One sentence context]
- **Actions taken**: [2-3 sentences on what candidate did]
- **Results**: [One sentence on outcomes]
- **Follow-up insights**: [What you learned from probing]
- **Assessment**: [Strong/solid/weak example and why]
- **Level calibration**: [Above-scope/at-scope/below-scope for target level]

### [Leadership Principle 3]
**[Strength/Mixed/Weakness]**

- **Question asked**: [Brief description]
- **Situation summary**: [One sentence context]
- **Actions taken**: [2-3 sentences on what candidate did]
- **Results**: [One sentence on outcomes]
- **Follow-up insights**: [What you learned from probing]
- **Assessment**: [Strong/solid/weak example and why]
- **Level calibration**: [Above-scope/at-scope/below-scope for target level]

---

## Overall Assessment

### Key Strengths
1. [FILL IN]
2. [FILL IN]
3. [FILL IN]

### Areas of Concern
1. [FILL IN]
2. [FILL IN]

### Yellow Flags (if any)
- [FILL IN or remove section]

---

## Debrief Preparation

### Key Points to Raise
1. [FILL IN]
2. [FILL IN]

### Questions for Panel
1. [FILL IN]
2. [FILL IN]

### Areas Needing Clarification
- [FILL IN]

---

## Next Steps

- [ ] Complete this feedback document
- [ ] Submit feedback in system (due within 24 hours)
- [ ] Review other panel feedback
- [ ] Prepare for debrief meeting

---

**Draft Created:** {datetime.now().strftime('%Y-%m-%d %H:%M')}

**Instructions:** Use #bar-raiser-interview-feedback steering file with Kiro to help complete this document with detailed analysis.
"""
    
    # Write document
    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return filepath


def main():
    """Main execution"""
    if len(sys.argv) < 3:
        print("Usage: interview-summary.py <candidate_name> <interview_date_YYYY-MM-DD>")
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
    
    # Generate draft feedback document
    filepath = generate_summary_document(candidate_name, interview_date, event)
    
    print(f"✅ Draft interview feedback created:")
    print(f"   {filepath}")
    print()
    print(f"📝 Open in Obsidian: obsidian://open?vault=Obsidian&file={filepath.relative_to(OBSIDIAN_ROOT)}")
    print()
    print(f"💡 Use #bar-raiser-interview-feedback steering file with Kiro to complete")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
