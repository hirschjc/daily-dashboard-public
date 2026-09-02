#!/usr/bin/env python3
"""
Process Running Tasks - Handle Update Task and Complete Task actions
Reads from "Running tasks to feed Kiro.md" and processes task operations
"""

import os
import sys
import re
from datetime import datetime
from pathlib import Path

# Configuration
SCRIPT_DIR = Path(__file__).parent.parent
OBSIDIAN_PATH = SCRIPT_DIR.parent / "Obsidian"
RUNNING_TASKS_FILE = OBSIDIAN_PATH / "Running tasks to feed Kiro.md"
DAILY_NOTES_DIR = OBSIDIAN_PATH / "Daily Notes"
TODOS_DIR = OBSIDIAN_PATH / "To-Dos"
PROJECTS_DIR = OBSIDIAN_PATH / "Projects"

# Task file categories and section mapping
TASK_FILES = [
    "Recruiting & Hiring.md",
    "Strategic Planning.md",
    "Tech & Product.md",
    "Operations & Partnerships.md",
    "Marketing & Communications.md",
    "International.md",
    "People & Talent.md",
    "Professional Growth.md",
    "Admin.md",
    "Personal.md",
    "Backlog.md"
]

SECTION_KEYWORDS = {
    'recruiting': 'Recruiting & Hiring.md',
    'hiring': 'Recruiting & Hiring.md',
    'interview': 'Recruiting & Hiring.md',
    'candidate': 'Recruiting & Hiring.md',
    'onboarding': 'Recruiting & Hiring.md',
    'strategic': 'Strategic Planning.md',
    'planning': 'Strategic Planning.md',
    'prfaq': 'Strategic Planning.md',
    'pr-faq': 'Strategic Planning.md',
    'exec': 'Strategic Planning.md',
    'op1': 'Strategic Planning.md',
    'tech': 'Tech & Product.md',
    'product': 'Tech & Product.md',
    'brd': 'Tech & Product.md',
    'dashboard': 'Tech & Product.md',
    'quicksuite': 'Tech & Product.md',
    'api': 'Tech & Product.md',
    'operations': 'Operations & Partnerships.md',
    'partnerships': 'Operations & Partnerships.md',
    'partner': 'Operations & Partnerships.md',
    'food bank': 'Operations & Partnerships.md',
    'swa': 'Operations & Partnerships.md',
    'flex': 'Operations & Partnerships.md',
    'delivery': 'Operations & Partnerships.md',
    'marcomm': 'Marketing & Communications.md',
    'marketing': 'Marketing & Communications.md',
    'communications': 'Marketing & Communications.md',
    'international': 'International.md',
    'uk': 'International.md',
    'people': 'People & Talent.md',
    'talent': 'People & Talent.md',
    'feedback': 'People & Talent.md',
    '1:1': 'People & Talent.md',
    'annual review': 'People & Talent.md',
    'growth': 'Professional Growth.md',
    'professional': 'Professional Growth.md',
    'learning': 'Professional Growth.md',
    'training': 'Professional Growth.md',
    'admin': 'Admin.md',
    'schedule': 'Admin.md',
    'meeting': 'Admin.md',
    'agenda': 'Admin.md',
    'goals': 'Admin.md',
    'personal': 'Personal.md',
    'backlog': 'Backlog.md'
}

# Default file when no keyword matches — use Backlog, not Tech & Product,
# to avoid Tech & Product becoming a second catch-all
DEFAULT_TASK_FILE = 'Backlog.md'

def get_latest_daily_note():
    """Find the most recent daily note"""
    if not DAILY_NOTES_DIR.exists():
        return None
    
    daily_notes = sorted(DAILY_NOTES_DIR.glob("*.md"), reverse=True)
    for note in daily_notes:
        if re.match(r'\d{4}-\d{2}-\d{2}\.md', note.name):
            return note
    return None

def extract_core_task_name(task_description):
    """Extract the core task name from update instructions like 'Add a date for TurboSNAP'"""
    # Remove common instruction prefixes
    desc = task_description.strip()
    desc = re.sub(r'^(add a date for|prioritize|update|change date for|mark as waiting)\s+', '', desc, flags=re.IGNORECASE)
    desc = re.sub(r'^(the|a|an)\s+', '', desc, flags=re.IGNORECASE)
    return desc

def find_task_in_files(task_description):
    """Search for a task across all task files with fuzzy matching"""
    # Clean the task description for matching
    clean_desc = task_description.strip().lower()
    # Remove checkbox markers for matching
    clean_desc = re.sub(r'^\s*-\s*\[[x ]\]\s*', '', clean_desc)
    
    # Extract core task name (remove instruction prefixes)
    core_name = extract_core_task_name(clean_desc)
    
    # Extract key words (ignore common words)
    stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'for', 'to', 'of', 'in', 'on', 'at', 'add', 'date', 'prioritize', 'update', 'change', 'mark', 'waiting', 'testing'}
    key_words = [w for w in core_name.split() if w not in stop_words and len(w) > 2]
    
    # If we have very few key words, use the original description
    if len(key_words) < 2:
        key_words = [w for w in clean_desc.split() if w not in stop_words and len(w) > 2]
    
    best_match = None
    best_score = 0
    
    for task_file in TASK_FILES:
        file_path = TODOS_DIR / task_file
        if not file_path.exists():
            continue
        
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        
        for i, line in enumerate(lines):
            # Check if this is a task line
            if not line.strip().startswith('- ['):
                continue
            
            line_lower = line.lower()
            
            # Calculate match score based on key words present
            score = sum(1 for word in key_words if word in line_lower)
            
            # Bonus for exact phrase match of core name
            if core_name in line_lower:
                score += 10
            
            # Bonus for exact phrase match of original description
            if clean_desc in line_lower:
                score += 15
            
            # Update best match if this is better
            if score > best_score:
                best_score = score
                best_match = (file_path, i, line)
    
    # Require at least 90% of key words to match (high confidence only)
    min_threshold = max(2, len(key_words) * 0.90)
    
    if best_match and best_score >= min_threshold:
        return best_match
    
    return None, None, None

def move_task_to_file(task_description, target_file):
    """Move a task from one file to another"""
    # Find the task
    source_file, line_num, task_line = find_task_in_files(task_description)
    
    if source_file is None:
        return False, f"Task not found: {task_description[:50]}..."
    
    # Don't move if already in target file
    if source_file.name == target_file:
        return True, f"Task already in {target_file}"
    
    # Remove from source file
    with open(source_file, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    task_content = lines[line_num]
    del lines[line_num]
    
    with open(source_file, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    
    # Add to target file (at the top after any headers)
    target_path = TODOS_DIR / target_file
    if not target_path.exists():
        return False, f"Target file not found: {target_file}"
    
    with open(target_path, 'r', encoding='utf-8') as f:
        target_lines = f.readlines()
    
    # Find first task line or insert after first blank line
    insert_pos = 0
    for i, line in enumerate(target_lines):
        if line.strip().startswith('- ['):
            insert_pos = i
            break
        elif line.strip() == '' and i > 0:
            insert_pos = i + 1
    
    if insert_pos == 0:
        target_lines.append('\n')
        insert_pos = len(target_lines)
    
    target_lines.insert(insert_pos, task_content)
    
    with open(target_path, 'w', encoding='utf-8') as f:
        f.writelines(target_lines)
    
    return True, f"Moved task from {source_file.name} to {target_file}"


def update_task(task_description, update_instruction):
    """Update an existing task based on natural language instruction"""
    file_path, line_num, original_line = find_task_in_files(task_description)
    
    if file_path is None:
        return False, f"Task not found: {task_description[:50]}..."
    
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # Get the original task line
    task_line = lines[line_num].strip()
    
    # Parse the update instruction and apply changes
    updated_line = task_line
    
    # Handle different update patterns
    instruction_lower = update_instruction.lower()
    
    # Check for move to different section/file
    section_match = re.search(r'\(([^)]+)\)', update_instruction)
    if section_match or 'move to' in instruction_lower:
        section_hint = section_match.group(1).lower() if section_match else None
        
        # Extract section from "move to X" pattern
        if not section_hint and 'move to' in instruction_lower:
            move_match = re.search(r'move to\s+(\w+)', instruction_lower)
            if move_match:
                section_hint = move_match.group(1)
        
        if section_hint:
            # Find matching file
            target_file = None
            for keyword, filename in SECTION_KEYWORDS.items():
                if keyword in section_hint:
                    target_file = filename
                    break
            
            if target_file:
                return move_task_to_file(task_description, target_file)
    
    # Add date
    if 'add' in instruction_lower and '📅' in update_instruction:
        date_match = re.search(r'📅\s*(\d{4}-\d{2}-\d{2})', update_instruction)
        if date_match:
            date_str = f"📅 {date_match.group(1)}"
            if date_str not in updated_line:
                updated_line += f" {date_str}"
    
    # Add priority flag
    if 'priority' in instruction_lower or 'prioritize' in instruction_lower or '🔥' in update_instruction:
        if '🔥' not in updated_line:
            # Insert priority flag after checkbox
            updated_line = re.sub(r'(- \[[x ]\])', r'\1 🔥', updated_line)
    
    # Add person assignment
    person_match = re.search(r'\[\[([^\]]+)\]\]', update_instruction)
    if person_match:
        person_ref = person_match.group(0)
        if person_ref not in updated_line:
            updated_line += f" 👤 {person_ref}"
    
    # Change date
    if 'change date' in instruction_lower or 'update date' in instruction_lower:
        date_match = re.search(r'📅\s*(\d{4}-\d{2}-\d{2})', update_instruction)
        if date_match:
            new_date = date_match.group(1)
            updated_line = re.sub(r'📅\s*\d{4}-\d{2}-\d{2}', f'📅 {new_date}', updated_line)
    
    # Mark as waiting
    if 'waiting' in instruction_lower or '⏸️' in update_instruction:
        updated_line = updated_line.replace('- [ ]', '- [x]')
        if '⏸️' not in updated_line:
            waiting_match = re.search(r'waiting (?:on |for )?(.+?)(?:\s|$)', instruction_lower)
            if waiting_match:
                waiting_on = waiting_match.group(1).strip()
                updated_line += f" ⏸️ Awaiting {waiting_on}"
    
    # Replace the line
    lines[line_num] = updated_line if updated_line.endswith('\n') else updated_line + '\n'
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    
    return True, f"Updated task in {file_path.name}"

def complete_task(task_description):
    """Mark a task as complete - remove from task file and add to daily note"""
    file_path, line_num, original_line = find_task_in_files(task_description)
    
    if file_path is None:
        return False, f"Task not found: {task_description[:50]}..."
    
    # Remove from task file
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    task_line = lines[line_num].strip()
    del lines[line_num]
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    
    # Add to daily note
    daily_note = get_latest_daily_note()
    if daily_note is None:
        return False, "No daily note found"
    
    with open(daily_note, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Find or create "Done Today" section
    done_section_match = re.search(r'##\s*✅\s*Done Today', content, re.IGNORECASE)
    
    # Convert task to completed format
    completed_task = re.sub(r'^\s*-\s*\[[x ]\]\s*', '- ✅ ', task_line)
    if not completed_task.startswith('- ✅'):
        completed_task = f"- ✅ {task_line.lstrip('- ')}"
    
    if done_section_match:
        # Add after the Done Today header
        insert_pos = done_section_match.end()
        # Find the end of the line
        next_newline = content.find('\n', insert_pos)
        if next_newline != -1:
            insert_pos = next_newline + 1
        content = content[:insert_pos] + completed_task + '\n' + content[insert_pos:]
    else:
        # Add Done Today section at the end
        if not content.endswith('\n'):
            content += '\n'
        content += f"\n## ✅ Done Today\n{completed_task}\n"
    
    with open(daily_note, 'w', encoding='utf-8') as f:
        f.write(content)
    
    return True, f"Completed task from {file_path.name} and added to {daily_note.name}"

def assign_task(task_description, person_ref):
    """Assign a person to an existing task"""
    file_path, line_num, original_line = find_task_in_files(task_description)
    
    if file_path is None:
        return False, f"Task not found: {task_description[:50]}..."
    
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    task_line = lines[line_num].rstrip('\n')
    
    # Don't add duplicate assignment
    if person_ref in task_line:
        return True, f"Person already assigned in {file_path.name}"
    
    # Append assignee
    task_line = task_line.rstrip() + f" 👤 {person_ref}"
    lines[line_num] = task_line + '\n'
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    
    return True, f"Assigned {person_ref} to task in {file_path.name}"


def prioritize_task(task_description):
    """Add 🔥 urgency flag to an existing task"""
    file_path, line_num, original_line = find_task_in_files(task_description)
    
    if file_path is None:
        return False, f"Task not found: {task_description[:50]}..."
    
    with open(file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    task_line = lines[line_num].rstrip('\n')
    
    if '🔥' in task_line:
        return True, f"Task already marked urgent in {file_path.name}"
    
    task_line = task_line.rstrip() + ' 🔥'
    lines[line_num] = task_line + '\n'
    
    with open(file_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    
    return True, f"Marked task urgent in {file_path.name}"


def add_task(task_description, section_hint=None):
    """Add a new task to the appropriate task file"""
    
    # ── Dedup check ──────────────────────────────────────────────────────────
    # Before adding, check if a sufficiently similar task already exists.
    # This prevents duplicates when the same task is submitted via Running Tasks
    # multiple times or when a task already exists from a previous session.
    existing_file, existing_line, existing_text = find_task_in_files(task_description)
    if existing_file is not None:
        # Calculate similarity: if core words overlap >= 90%, treat as duplicate
        clean_new = task_description.strip().lower()
        clean_existing = existing_text.strip().lower()
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'for', 'to', 'of', 'in', 'on', 'at'}
        new_words = set(w for w in clean_new.split() if w not in stop_words and len(w) > 2)
        existing_words = set(w for w in clean_existing.split() if w not in stop_words and len(w) > 2)
        if new_words and existing_words:
            overlap = len(new_words & existing_words) / min(len(new_words), len(existing_words))
            if overlap >= 0.9:
                return False, f"Duplicate skipped — similar task already exists in {existing_file.name}: {existing_text.strip()[:80]}"
    else:
        # Fallback: find_task_in_files() returned nothing (keyword score below threshold).
        # Scan all task lines directly to catch near-duplicates where the new task has
        # more words than the existing task, causing the keyword score to fall short.
        # Uses bidirectional overlap: checks both "how much of the new task appears in
        # the existing task" and "how much of the existing task appears in the new task",
        # taking the max. This catches cases like submitting a longer reformulation of a
        # shorter existing task (or vice versa).
        clean_new = task_description.strip().lower()
        stop_words = {'the', 'a', 'an', 'and', 'or', 'but', 'for', 'to', 'of', 'in', 'on', 'at'}
        new_words = set(w for w in clean_new.split() if w not in stop_words and len(w) > 2)
        if new_words:
            for task_file in TASK_FILES:
                file_path = TODOS_DIR / task_file
                if not file_path.exists():
                    continue
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                for line in lines:
                    if not line.strip().startswith('- ['):
                        continue
                    clean_line = line.strip().lower()
                    existing_words = set(w for w in clean_line.split() if w not in stop_words and len(w) > 2)
                    if not existing_words:
                        continue
                    intersection = new_words & existing_words
                    # Bidirectional overlap: take the max of both directions so we catch
                    # cases where either task is substantially contained in the other.
                    overlap_new_in_existing = len(intersection) / len(new_words)
                    overlap_existing_in_new = len(intersection) / len(existing_words)
                    overlap = max(overlap_new_in_existing, overlap_existing_in_new)
                    # Require both a meaningful overlap (≥65%) and at least 3 words in
                    # common to avoid false positives on short tasks that share generic words.
                    if overlap >= 0.65 and len(intersection) >= 3:
                        return False, f"Duplicate skipped — similar task already exists in {task_file}: {line.strip()[:80]}"
    # ─────────────────────────────────────────────────────────────────────────

    # Determine target file from section hint
    target_file = DEFAULT_TASK_FILE  # default to Backlog, not Tech & Product
    
    if section_hint:
        hint_lower = section_hint.lower()
        for keyword, filename in SECTION_KEYWORDS.items():
            if keyword in hint_lower:
                target_file = filename
                break
    else:
        # Also try to infer category from the task description itself
        desc_lower = task_description.lower()
        for keyword, filename in SECTION_KEYWORDS.items():
            if keyword in desc_lower:
                target_file = filename
                break
    
    target_path = TODOS_DIR / target_file
    if not target_path.exists():
        return False, f"Target file not found: {target_file}"
    
    # Read the file
    with open(target_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()
    
    # Find insertion point (after header, before first task or after first blank line)
    insert_pos = 0
    for i, line in enumerate(lines):
        if line.strip().startswith('- ['):
            insert_pos = i
            break
        elif line.strip() == '' and i > 0:
            insert_pos = i + 1
    
    if insert_pos == 0:
        lines.append('\n')
        insert_pos = len(lines)
    
    # Insert the task
    task_line = f"- [ ] {task_description}\n"
    lines.insert(insert_pos, task_line)
    
    # Write back
    with open(target_path, 'w', encoding='utf-8') as f:
        f.writelines(lines)
    
    return True, f"Added task to {target_file}"

def add_project(project_name, options=None):
    """Create a new project page in the Obsidian Projects folder.

    Options (all optional, parsed from the parenthetical hint):
        folder   - subfolder under Projects/ (e.g. "PR-FAQs")
        owner    - alias or [[wiki-link]] for the owner
        tier     - priority tier number (1-4)
        goals    - comma-separated goal IDs
        overview - one-line description
    """
    opts = {}
    if options:
        # Parse key: value pairs separated by commas
        for part in options.split(','):
            part = part.strip()
            if ':' in part:
                k, v = part.split(':', 1)
                opts[k.strip().lower()] = v.strip()

    folder   = opts.get('folder', '')
    owner    = opts.get('owner', '')
    tier_raw = opts.get('tier', '')
    goals    = opts.get('goals', '')
    overview = opts.get('overview', '')

    # Resolve subfolder
    if folder:
        target_dir = PROJECTS_DIR / folder
    else:
        target_dir = PROJECTS_DIR

    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / f"{project_name}.md"

    if target_path.exists():
        return False, f"Project page already exists: {target_path.relative_to(OBSIDIAN_PATH)}"

    # Build frontmatter
    tier_num = tier_raw.strip() if tier_raw else ''
    tier_labels = {'1': '1-critical', '2': '2-high', '3': '3-medium', '4': '4-lower'}
    priority = tier_labels.get(tier_num, '')

    fm_lines = ['---']
    if priority:
        fm_lines.append(f'priority: {priority}')
    if tier_num:
        fm_lines.append(f'tier: {tier_num}')
    if goals:
        goal_list = [g.strip() for g in goals.split(',') if g.strip()]
        fm_lines.append(f'goals: [{", ".join(goal_list)}]')
    fm_lines.append('---')
    frontmatter = '\n'.join(fm_lines) + '\n\n'

    # Resolve owner line
    owner_line = ''
    if owner:
        if owner.startswith('[['):
            owner_line = f'**Owner:** {owner}\n'
        else:
            # Try to find full name from People pages
            alias = owner.lstrip('@')
            people_dir = OBSIDIAN_PATH / 'People'
            found_name = None
            if people_dir.exists():
                for p in people_dir.rglob('*.md'):
                    if f'@{alias}' in p.stem:
                        # Stem is like "Person Name @alias"
                        found_name = p.stem
                        break
            if found_name:
                owner_line = f'**Owner:** [[{found_name}]]\n'
            else:
                owner_line = f'**Owner:** @{alias}\n'

    today = datetime.now().strftime('%Y-%m-%d')

    content = (
        f"{frontmatter}"
        f"# {project_name}\n\n"
        f"{owner_line}"
        f"**Status:** Active\n"
        f"**Started:** {today}\n\n"
        f"---\n\n"
        f"## Overview\n\n"
        f"{overview if overview else '_Add overview here._'}\n\n"
        f"---\n\n"
        f"## Goals & Success Criteria\n\n"
        f"- \n\n"
        f"---\n\n"
        f"## Key Stakeholders\n\n"
        f"- \n\n"
        f"---\n\n"
        f"## Related Tasks\n\n"
        f"- \n\n"
        f"---\n\n"
        f"## Recent Updates\n\n"
        f"### {today}\n"
        f"- Project created\n\n"
        f"---\n\n"
        f"## Next Steps\n\n"
        f"1. \n"
    )

    with open(target_path, 'w', encoding='utf-8') as f:
        f.write(content)

    rel_path = target_path.relative_to(OBSIDIAN_PATH)
    return True, f"Created project page: {rel_path}"


def process_running_tasks():
    """Process all tasks in the running tasks file"""
    if not RUNNING_TASKS_FILE.exists():
        return {"success": False, "error": "Running tasks file not found"}
    
    with open(RUNNING_TASKS_FILE, 'r', encoding='utf-8') as f:
        content = f.read()
    
    lines = content.split('\n')
    results = []
    processed_lines = []
    active_section = True
    
    for line in lines:
        # Check if we've hit the separator
        if line.strip() == '---':
            active_section = False
            processed_lines.append(line)
            continue
        
        # Only process lines in the Active Requests section
        if not active_section:
            processed_lines.append(line)
            continue
        
        stripped = line.strip()
        
        # Check for Assign Task action
        # Formats:
        #   "Assign task: [description] to 👤[[Person]]"   (person at end)
        #   "Assign task: 👤[[Person]] to [description]"   (person at start)
        assign_match = re.match(r'^-?\s*[Aa]ssign [Tt]ask:\s*(.+)', stripped)
        if assign_match:
            full_instruction = assign_match.group(1).strip()
            # Extract person reference [[...]]
            person_match = re.search(r'(?:👤\s*)?\[\[([^\]]+)\]\]', full_instruction)
            if person_match:
                person_ref = '[[' + person_match.group(1) + ']]'
                # Remove the person ref (and optional 👤 prefix and "to" connectors) to get task description
                task_desc = re.sub(r'👤\s*\[\[[^\]]+\]\]', '', full_instruction)
                task_desc = re.sub(r'\bto\b', '', task_desc, flags=re.IGNORECASE)
                task_desc = task_desc.strip().strip('-').strip()
                if not task_desc:
                    results.append(f"❌ Assign: Could not extract task description from: {full_instruction[:50]}")
                    processed_lines.append(line)
                    continue
                success, message = assign_task(task_desc, person_ref)
                results.append(f"{'✅' if success else '❌'} Assign: {message}")
                if not success:
                    processed_lines.append(line)
            else:
                results.append(f"❌ Assign: No person reference found in: {full_instruction[:50]}")
                processed_lines.append(line)
            continue

        # Check for Prioritize Task action
        # Formats: "Prioritize task: [description]"
        #          "Increase priority: [description]"
        #          "Increase Priority: [description]"
        #          "Make priority: [description]"
        #          "Bump priority: [description]"
        prioritize_match = re.match(
            r'^-?\s*(?:[Pp]rioritize [Tt]ask|[Ii]ncrease [Pp]riority|[Mm]ake [Pp]riority|[Bb]ump [Pp]riority):\s*(.+)',
            stripped
        )
        if prioritize_match:
            raw = prioritize_match.group(1).strip()
            # Support semicolon-separated list: "Increase Priority: task1; task2"
            task_descs = [t.strip() for t in raw.split(';') if t.strip()]
            any_failed = False
            for task_desc in task_descs:
                task_desc_clean = re.sub(r'\s*👤\s*\S+', '', task_desc).strip()
                success, message = prioritize_task(task_desc_clean)
                results.append(f"{'✅' if success else '❌'} Prioritize: {message}")
                if not success:
                    any_failed = True
            if any_failed:
                processed_lines.append(line)
            continue

        # Check for Add Task action
        add_match = re.match(r'^-?\s*[Aa]dd [Tt]ask:\s*(.+?)(?:\s*\(([^)]+)\))?$', stripped)
        if add_match:
            task_desc = add_match.group(1).strip()
            section_hint = add_match.group(2).strip() if add_match.group(2) else None
            success, message = add_task(task_desc, section_hint)
            results.append(f"{'✅' if success else '❌'} Add: {message}")
            if not success:
                processed_lines.append(line)
            continue

        # Check for Add Project action
        # Format: "Add Project: Project Name (folder: PR-FAQs, owner: alias, tier: 2)"
        # All options in the parenthetical are optional.
        add_proj_match = re.match(r'^-?\s*[Aa]dd [Pp]roject:\s*(.+?)(?:\s*\(([^)]+)\))?$', stripped)
        if add_proj_match:
            proj_name = add_proj_match.group(1).strip()
            proj_options = add_proj_match.group(2).strip() if add_proj_match.group(2) else None
            success, message = add_project(proj_name, proj_options)
            results.append(f"{'✅' if success else '❌'} Project: {message}")
            if not success:
                processed_lines.append(line)
            continue
        
        # Check for Update Task action - now supports both formats:
        # 1. "Update task: [description] -> [full new line]" (explicit)
        # 2. "Update task: [description] - [what to change]" (natural language)
        update_explicit_match = re.match(r'^-?\s*[Uu]pdate [Tt]ask:\s*(.+?)\s*->\s*(.+)', stripped)
        update_natural_match = re.match(r'^-?\s*[Uu]pdate [Tt]ask:\s*(.+?)\s*-\s*(.+)', stripped)
        
        if update_explicit_match:
            task_desc = update_explicit_match.group(1).strip()
            new_content = update_explicit_match.group(2).strip()
            # For explicit format, replace entire line
            file_path, line_num, _ = find_task_in_files(task_desc)
            if file_path:
                with open(file_path, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                lines[line_num] = new_content if new_content.endswith('\n') else new_content + '\n'
                with open(file_path, 'w', encoding='utf-8') as f:
                    f.writelines(lines)
                results.append(f"✅ Update: Updated task in {file_path.name}")
            else:
                results.append(f"❌ Update: Task not found")
                processed_lines.append(line)
            continue
        elif update_natural_match:
            task_desc = update_natural_match.group(1).strip()
            update_instruction = update_natural_match.group(2).strip()
            # Route "Update task: prioritize X" to prioritize_task directly
            if re.match(r'^prioritize\b', update_instruction, re.IGNORECASE):
                success, message = prioritize_task(task_desc)
                results.append(f"{'✅' if success else '❌'} Prioritize (via Update): {message}")
            else:
                success, message = update_task(task_desc, update_instruction)
                results.append(f"{'✅' if success else '❌'} Update: {message}")
            if not success:
                processed_lines.append(line)
            continue
        
        # Check for Complete Task action (with optional bullet)
        complete_match = re.match(r'^-?\s*[Cc]omplete [Tt]ask:\s*(.+)', stripped)
        if complete_match:
            task_desc = complete_match.group(1).strip()
            success, message = complete_task(task_desc)
            results.append(f"{'✅' if success else '❌'} Complete: {message}")
            # Remove the line if successful, keep it if failed
            if not success:
                processed_lines.append(line)
            continue
        
        # Keep other lines as-is
        processed_lines.append(line)
    
    # Write back the processed content
    with open(RUNNING_TASKS_FILE, 'w', encoding='utf-8') as f:
        f.write('\n'.join(processed_lines))
    
    summary = '\n'.join(results) if results else "No tasks processed"
    
    return {
        "success": True,
        "summary": summary,
        "count": len(results)
    }

def main():
    """Main execution"""
    print("Processing Running Tasks...")
    result = process_running_tasks()
    
    if result["success"]:
        print(f"\n✅ Success! Processed {result['count']} tasks")
        print(f"\n{result['summary']}")
        return 0
    else:
        print(f"\n❌ Error: {result['error']}")
        return 1

if __name__ == "__main__":
    sys.exit(main())
