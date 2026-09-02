#!/usr/bin/env python3
"""
Test Phase 2 Implementation - Enhanced Task Processor
"""

import sys
from pathlib import Path

# Add scripts directory to path
obsidian_scripts = Path.home() / "Downloads/Obsidian" / ".scripts"
sys.path.insert(0, str(obsidian_scripts))

# Import with dash in filename
import importlib.util
spec = importlib.util.spec_from_file_location("process_task_feed", obsidian_scripts / "process-task-feed.py")
process_task_feed = importlib.util.module_from_spec(spec)
spec.loader.exec_module(process_task_feed)

parse_assign_task = process_task_feed.parse_assign_task
parse_prioritize_task = process_task_feed.parse_prioritize_task
parse_update_task_metadata = process_task_feed.parse_update_task_metadata
ActionType = process_task_feed.ActionType


def test_parse_assign_task():
    """Test parsing assign task commands"""
    print("Testing parse_assign_task...")
    
    # Test basic assign
    line = 'Assign task "Review budget doc" to Teammate Two'
    result = parse_assign_task(line)
    
    assert result is not None, "Should parse assign command"
    assert result.action_type == ActionType.ASSIGN, "Should be ASSIGN type"
    assert "Review budget doc" in result.description, "Should extract description"
    assert len(result.people_refs) > 0, "Should have people refs"
    
    print("✅ parse_assign_task works")


def test_parse_prioritize_task():
    """Test parsing prioritize task commands"""
    print("Testing parse_prioritize_task...")
    
    # Test basic prioritize
    line = 'Prioritize task "Send email to Test Manager"'
    result = parse_prioritize_task(line)
    
    assert result is not None, "Should parse prioritize command"
    assert result.action_type == ActionType.PRIORITIZE, "Should be PRIORITIZE type"
    assert "email" in result.description.lower(), f"Should extract description, got: {result.description}"
    assert '🔥' in result.emoji_tags, "Should have priority emoji"
    
    print("✅ parse_prioritize_task works")


def test_parse_update_task_metadata():
    """Test parsing update task metadata commands"""
    print("Testing parse_update_task_metadata...")
    
    # Test update with date
    line = 'Update task "Review doc": add due date 2026-02-20'
    result = parse_update_task_metadata(line)
    
    assert result is not None, "Should parse update command"
    assert result.action_type == ActionType.UPDATE_TASK, "Should be UPDATE_TASK type"
    assert "Review doc" in result.description, "Should extract description"
    assert result.date is not None, "Should extract date"
    
    # Test update with person
    line2 = 'Update task "Send report": assigned to Mary'
    result2 = parse_update_task_metadata(line2)
    
    assert result2 is not None, "Should parse update with person"
    assert len(result2.people_refs) > 0, "Should have people refs"
    
    print("✅ parse_update_task_metadata works")


def test_person_lookup():
    """Test person lookup integration"""
    print("Testing person lookup...")
    
    from person_lookup import get_person_lookup
    
    people_dir = Path.home() / "Downloads/Obsidian" / "People"
    if not people_dir.exists():
        print("⚠️  People directory not found, skipping person lookup test")
        return
    
    lookup = get_person_lookup(people_dir)
    
    # Test lookup by first name
    person = lookup.lookup("April")
    if person:
        print(f"   Found: {person.name} (@{person.alias})")
        assert person.alias, "Should have alias"
    else:
        print("   No person found for 'April' (may be expected)")
    
    print("✅ person_lookup integration works")


def main():
    """Run all tests"""
    print("=" * 60)
    print("Phase 2 Implementation Tests")
    print("=" * 60)
    print()
    
    try:
        test_parse_assign_task()
        test_parse_prioritize_task()
        test_parse_update_task_metadata()
        test_person_lookup()
        
        print()
        print("=" * 60)
        print("✅ All Phase 2 tests passed!")
        print("=" * 60)
        
    except AssertionError as e:
        print()
        print("=" * 60)
        print(f"❌ Test failed: {e}")
        print("=" * 60)
        sys.exit(1)
    except Exception as e:
        print()
        print("=" * 60)
        print(f"❌ Error running tests: {e}")
        print("=" * 60)
        sys.exit(1)


if __name__ == "__main__":
    main()
