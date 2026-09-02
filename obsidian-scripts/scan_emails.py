#!/usr/bin/env python3
"""
Email Scanner for Daily Prep
Scans emails from key people and meeting prep docs
"""

import json
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

# Key people to monitor.
#
# Real addresses are deliberately NOT checked in — they're other people's data.
# Create `people.config.json` next to this script (it's gitignored):
#
#   {
#     "directs":    ["someone@example.com", "another@example.com"],
#     "leadership": ["manager@example.com"]
#   }
#
# Override the location with PEOPLE_CONFIG if you keep it elsewhere.
PEOPLE_CONFIG = Path(
    os.environ.get("PEOPLE_CONFIG", Path(__file__).parent / "people.config.json")
)


def load_key_people():
    """Load the watch list from config, or return empty groups if absent."""
    if PEOPLE_CONFIG.exists():
        with open(PEOPLE_CONFIG) as f:
            return json.load(f)
    print(
        f"⚠️  No watch list found at {PEOPLE_CONFIG} — no one is being monitored.\n"
        "   See people.config.example.json to set one up.",
        file=sys.stderr,
    )
    return {'directs': [], 'leadership': []}


KEY_PEOPLE = load_key_people()

# Action keywords to detect
ACTION_KEYWORDS = ['can you', 'need your', 'approval', 'review', 'please']
URGENT_KEYWORDS = ['today', 'urgent', 'asap', 'eod', 'time-sensitive']

def format_time_ago(iso_time):
    """Convert ISO time to 'X hours ago' format"""
    try:
        dt = datetime.fromisoformat(iso_time.replace('Z', '+00:00'))
        now = datetime.now(dt.tzinfo)
        delta = now - dt
        
        if delta.days > 0:
            return f"{delta.days}d ago"
        hours = delta.seconds // 3600
        if hours > 0:
            return f"{hours}h ago"
        minutes = delta.seconds // 60
        return f"{minutes}m ago"
    except:
        return iso_time

def scan_emails(emails_data):
    """
    Scan emails and categorize them
    
    Args:
        emails_data: Dict with an 'emails' array from your mail source
    
    Returns:
        Formatted markdown string
    """
    emails = emails_data.get('emails', [])
    
    if not emails:
        return "No recent emails found"
    
    # Categorize emails
    from_directs = []
    from_leadership = []
    meeting_prep = []
    action_requests = []
    
    for email in emails:
        sender = email.get('from', {}).get('emailAddress', {}).get('address', '').lower()
        subject = email.get('subject', 'No subject')
        received = email.get('receivedDateTime', '')
        has_attachments = email.get('hasAttachments', False)
        
        time_ago = format_time_ago(received)
        
        # Detect if needs action
        subject_lower = subject.lower()
        needs_action = any(keyword in subject_lower for keyword in ACTION_KEYWORDS + URGENT_KEYWORDS)
        action_flag = " 📬" if needs_action else ""
        
        # Check categories
        if sender in KEY_PEOPLE['directs']:
            sender_name = email.get('from', {}).get('emailAddress', {}).get('name', sender)
            from_directs.append(f"- {sender_name}: \"{subject}\" ({time_ago}){action_flag}")
        
        if sender in KEY_PEOPLE['leadership']:
            sender_name = email.get('from', {}).get('emailAddress', {}).get('name', sender)
            from_leadership.append(f"- {sender_name}: \"{subject}\" ({time_ago}){action_flag}")
        
        # Meeting prep (has attachments)
        if has_attachments:
            sender_name = email.get('from', {}).get('emailAddress', {}).get('name', sender)
            meeting_prep.append(f"- {sender_name}: \"{subject}\" + attachment ({time_ago}){action_flag}")
        
        # Action requests
        if needs_action:
            sender_name = email.get('from', {}).get('emailAddress', {}).get('name', sender)
            action_requests.append(f"- {sender_name}: \"{subject}\" ({time_ago})")
    
    # Format output
    output = ["## 📧 Email Scan (Last 24h)\n"]
    
    if from_directs or from_leadership:
        output.append("**From Directs & Leadership:**")
        output.extend(from_directs)
        output.extend(from_leadership)
        output.append("")
    
    if meeting_prep:
        output.append("**Meeting Prep:**")
        output.extend(meeting_prep[:5])  # Limit to 5
        output.append("")
    
    if action_requests:
        output.append("**Action Requests:**")
        output.extend(action_requests[:5])  # Limit to 5
        output.append("")
    
    if not (from_directs or from_leadership or meeting_prep or action_requests):
        return "No priority emails in last 24 hours"
    
    return "\n".join(output)

def main():
    """Main execution - reads JSON from stdin"""
    try:
        data = json.load(sys.stdin)
        formatted = scan_emails(data)
        print(formatted)
        return 0
    except json.JSONDecodeError as e:
        print(f"Error parsing JSON: {e}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
