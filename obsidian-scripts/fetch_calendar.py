#!/usr/bin/env python3
"""
Format Calendar Events for Daily Note
Takes calendar JSON from stdin and formats it for daily note
"""

import json
import sys
from datetime import datetime

def format_time(iso_time):
    """Convert ISO time to readable format"""
    try:
        dt = datetime.fromisoformat(iso_time.replace('Z', '+00:00'))
        # Convert to Pacific time
        dt = dt.astimezone()
        return dt.strftime("%I:%M %p").lstrip('0')
    except:
        return iso_time

def format_calendar_for_daily_note(events, date=None):
    """
    Format calendar events for daily note
    
    Args:
        events: List of calendar events
        date: datetime object (defaults to today)
    
    Returns:
        Formatted markdown string
    """
    if date is None:
        date = datetime.now()
    
    day_name = date.strftime("%A, %B %d")
    
    output = [f"**{day_name}**\n"]
    
    # Filter for accepted/organizer events only
    filtered_events = [
        e for e in events 
        if e.get("responseStatus") in ["accepted", "organizer"]
    ]
    
    if not filtered_events:
        output.append("No accepted calendar events for today")
        return "\n".join(output)
    
    # Separate all-day and timed events
    all_day = [e for e in filtered_events if e.get("isAllDay")]
    timed = [e for e in filtered_events if not e.get("isAllDay")]
    
    # Sort timed events by start time
    timed.sort(key=lambda x: x.get("start", ""))
    
    # Add all-day events first (skip OOTO/WFH for others)
    relevant_all_day = [
        e for e in all_day 
        if not any(x in e.get("subject", "") for x in ["OOTO", "WFH", "PTO"])
        or e.get("responseStatus") == "organizer"
    ]
    
    if relevant_all_day:
        for event in relevant_all_day:
            subject = event.get("subject", "Untitled")
            output.append(f"- **All Day**: {subject}")
        output.append("")
    
    # Add timed events
    for event in timed:
        subject = event.get("subject", "Untitled")
        start = format_time(event.get("start", ""))
        location = event.get("location", "")
        
        # Basic formatting
        line = f"- **{start}** - {subject}"
        
        # Add duration if available
        if event.get("end"):
            start_dt = datetime.fromisoformat(event["start"].replace('Z', '+00:00'))
            end_dt = datetime.fromisoformat(event["end"].replace('Z', '+00:00'))
            duration = (end_dt - start_dt).total_seconds() / 60
            if duration >= 60:
                line += f" ({duration/60:.1f} hr)"
            else:
                line += f" ({int(duration)} min)"
        
        # Add location if present and not a Zoom link
        if location and not location.startswith("http"):
            line += f" - {location}"
        
        output.append(line)
    
    return "\n".join(output)

def main():
    """Main execution - reads JSON from stdin"""
    try:
        # Read JSON from stdin
        data = json.load(sys.stdin)
        events = data.get("events", [])
        
        if not events:
            print("No calendar events found")
            return 1
        
        formatted = format_calendar_for_daily_note(events)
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
