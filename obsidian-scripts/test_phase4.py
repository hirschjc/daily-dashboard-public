#!/usr/bin/env python3
"""
Test Phase 4 Implementation
Tests task prioritization and context extraction
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "Obsidian" / ".scripts"))

def test_task_prioritizer():
    """Test task prioritization system"""
    print("Testing Task Prioritizer...")
    
    try:
        from task_prioritizer import TaskPrioritizer, generate_task_sections
        
        # Test loading tasks
        prioritizer = TaskPrioritizer()
        all_tasks = prioritizer.load_all_tasks()
        
        assert len(all_tasks) > 0, "Should load tasks"
        print(f"✓ Loaded {len(all_tasks)} tasks")
        
        # Test selecting top tasks
        top_tasks = prioritizer.select_top_tasks(all_tasks, count=15)
        assert len(top_tasks) <= 15, "Should return at most 15 tasks"
        assert all(not t.is_waiting for t in top_tasks), "Should exclude waiting tasks"
        print(f"✓ Selected {len(top_tasks)} top priority tasks")
        
        # Test selecting assorted tasks
        assorted_tasks = prioritizer.select_assorted_tasks(all_tasks, count=5)
        assert len(assorted_tasks) <= 5, "Should return at most 5 tasks"
        assert all(not t.is_urgent for t in assorted_tasks), "Should exclude urgent tasks"
        print(f"✓ Selected {len(assorted_tasks)} assorted tasks")
        
        # Test section generation
        top_section, assorted_section = generate_task_sections()
        assert "📊 Top Priority Tasks" in top_section, "Should have top tasks header"
        assert "🎲 Assorted Tasks" in assorted_section, "Should have assorted tasks header"
        print("✓ Generated task sections")
        
        print("✅ Task Prioritizer tests passed!\n")
        return True
        
    except Exception as e:
        print(f"❌ Task Prioritizer test failed: {e}\n")
        import traceback
        traceback.print_exc()
        return False


def test_context_extractor():
    """Test context extraction system"""
    print("Testing Context Extractor...")
    
    try:
        from context_extractor import ContextExtractor
        from datetime import date
        
        # Test initialization
        extractor = ContextExtractor()
        assert extractor.people_dir.exists(), "People directory should exist"
        assert extractor.projects_dir.exists(), "Projects directory should exist"
        print("✓ Context extractor initialized")
        
        # Test with a recent daily note
        daily_notes_dir = Path.home() / "Downloads/Obsidian" / "Daily Notes"
        recent_note = daily_notes_dir / f"{date.today().strftime('%Y-%m-%d')}.md"
        
        if not recent_note.exists():
            # Try yesterday
            from datetime import timedelta
            yesterday = date.today() - timedelta(days=1)
            recent_note = daily_notes_dir / f"{yesterday.strftime('%Y-%m-%d')}.md"
        
        if recent_note.exists():
            results = extractor.process_daily_note(recent_note)
            print(f"✓ Processed {recent_note.name}")
            print(f"  - Updated {results['people']} people pages")
            print(f"  - Updated {results['projects']} project pages")
            print(f"  - Updated {results['tasks']} project task lists")
        else:
            print("⚠️  No recent daily note found to test")
        
        print("✅ Context Extractor tests passed!\n")
        return True
        
    except Exception as e:
        print(f"❌ Context Extractor test failed: {e}\n")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Run all Phase 4 tests"""
    print("="*60)
    print("Phase 4 Implementation Tests")
    print("="*60)
    print()
    
    results = []
    
    # Test 1: Task Prioritizer
    results.append(test_task_prioritizer())
    
    # Test 2: Context Extractor
    results.append(test_context_extractor())
    
    # Summary
    print("="*60)
    print("Test Summary")
    print("="*60)
    passed = sum(results)
    total = len(results)
    print(f"Passed: {passed}/{total}")
    
    if passed == total:
        print("✅ All Phase 4 tests passed!")
        return 0
    else:
        print("❌ Some tests failed")
        return 1


if __name__ == '__main__':
    sys.exit(main())
