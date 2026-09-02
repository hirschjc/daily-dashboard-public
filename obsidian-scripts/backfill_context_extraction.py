#!/usr/bin/env python3
"""
Backfill Context Extraction
Process all daily notes since January 2026 to extract context and create links
"""

import sys
from pathlib import Path
from datetime import date, timedelta
import logging

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "Obsidian" / ".scripts"))

from context_extractor import process_daily_note

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

OBSIDIAN_ROOT = Path.home() / "Downloads/Obsidian"
DAILY_NOTES_DIR = OBSIDIAN_ROOT / "Daily Notes"


def get_daily_notes_since_january_2026():
    """Get all daily notes from January 1, 2026 onwards"""
    start_date = date(2026, 1, 1)
    today = date.today()
    
    notes = []
    current_date = start_date
    
    while current_date <= today:
        note_path = DAILY_NOTES_DIR / f"{current_date.strftime('%Y-%m-%d')}.md"
        if note_path.exists():
            notes.append(note_path)
        current_date += timedelta(days=1)
    
    return notes


def main():
    """Process all daily notes since January 2026"""
    print("="*60)
    print("Backfill Context Extraction - January 2026 to Present")
    print("="*60)
    print()
    
    # Get all daily notes
    notes = get_daily_notes_since_january_2026()
    
    if not notes:
        print("No daily notes found since January 2026")
        return 1
    
    print(f"Found {len(notes)} daily notes to process")
    print()
    
    # Process each note
    total_people_updates = 0
    total_project_updates = 0
    total_task_updates = 0
    processed_count = 0
    
    for i, note_path in enumerate(notes, 1):
        try:
            logger.info(f"Processing {note_path.name} ({i}/{len(notes)})")
            
            results = process_daily_note(note_path)
            
            total_people_updates += results['people']
            total_project_updates += results['projects']
            total_task_updates += results['tasks']
            processed_count += 1
            
            # Show progress every 10 notes
            if i % 10 == 0:
                print(f"Progress: {i}/{len(notes)} notes processed...")
        
        except Exception as e:
            logger.error(f"Error processing {note_path.name}: {e}")
            continue
    
    # Summary
    print()
    print("="*60)
    print("Backfill Complete!")
    print("="*60)
    print(f"Processed: {processed_count}/{len(notes)} notes")
    print(f"People pages updated: {total_people_updates}")
    print(f"Project pages updated: {total_project_updates}")
    print(f"Project task lists updated: {total_task_updates}")
    print()
    print("All context extracted and links created!")
    
    return 0


if __name__ == '__main__':
    sys.exit(main())
