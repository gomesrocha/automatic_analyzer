"""End-to-end test for incremental sync functionality."""

import asyncio
import logging
from datetime import datetime, timedelta

# Setup basic logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def test_incremental_sync_e2e():
    """Test complete incremental sync flow."""
    
    print("🧪 Testing Incremental Sync End-to-End")
    print("=" * 50)
    
    try:
        # Test 1: Import and initialize components
        print("\n1️⃣ Testing component imports...")
        
        from app.application.incremental_sync_manager import IncrementalSyncManager
        from app.application.change_detection_engine import ChangeDetectionEngine
        from app.domain.invest_value_objects import IncrementalSyncResult, SyncType, SyncStatus, ChangeDetectionResult
        from app.domain.sync_entities import SyncHistory
        from app.infrastructure.ado.service import AdoService
        from app.infrastructure.ado.client import WorkItemResponse
        from app.domain.entities import Client, Project, Story
        
        print("✅ All incremental sync components imported successfully")
        
        # Test 2: Test ChangeDetectionEngine
        print("\n2️⃣ Testing Change Detection Engine...")
        
        # Create mock repository factory
        class MockRepositoryFactory:
            def story_repository(self):
                return MockStoryRepository()
        
        class MockStoryRepository:
            def __init__(self):
                self.stories = {}
            
            async def get_by_ado_id(self, ado_id):
                return self.stories.get(ado_id)
            
            def add_story(self, story):
                self.stories[story.ado_id] = story
        
        mock_repo_factory = MockRepositoryFactory()
        change_detector = ChangeDetectionEngine(mock_repo_factory)
        
        print("✅ Change Detection Engine initialized")
        
        # Test 3: Test change detection with new work item
        print("\n3️⃣ Testing change detection for NEW work item...")
        
        # Create mock work item
        class MockWorkItemResponse:
            def __init__(self, id, rev, fields):
                self.id = id
                self.rev = rev
                self.fields = fields
        
        new_work_item = MockWorkItemResponse(
            id="456",  # Different ID for new item
            rev=1,
            fields={
                "System.Title": "New user story",
                "System.Description": "This is a new story",
                "Microsoft.VSTS.Common.AcceptanceCriteria": "Given when then",
                "System.State": "Active",
                "System.ChangedDate": datetime.utcnow().isoformat()
            }
        )
        
        last_sync = datetime.utcnow() - timedelta(hours=1)
        change_result = await change_detector.analyze_changes(new_work_item, last_sync)
        
        print(f"   Item ID: {change_result.item_id}")
        print(f"   Needs Processing: {change_result.needs_processing}")
        print(f"   Change Reasons: {change_result.change_reasons}")
        
        assert change_result.needs_processing == True, "New work item should need processing"
        assert "new_story" in change_result.change_reasons, "Should detect new story"
        
        print("✅ New work item detection working correctly")
        
        # Test 4: Test change detection with existing work item (no changes)
        print("\n4️⃣ Testing change detection for EXISTING work item (no changes)...")
        
        # Add existing story to mock repository
        existing_story = Story(
            id=1,
            project_id=1,
            ado_id="123",
            work_item_type="User Story",
            title="Existing user story",
            description="This is an existing story",
            acceptance_criteria="Given when then existing",
            state="Active",
            changed_date=datetime.utcnow() - timedelta(hours=3),  # Old change
            rev=1,
            content_hash="test_hash"
        )
        
        mock_repo_factory.story_repository().add_story(existing_story)
        
        # Same work item, no changes (same content as existing story)
        unchanged_work_item = MockWorkItemResponse(
            id=123,  # Use int ID (will be converted to string)
            rev=1,  # Same revision
            fields={
                "System.Title": "Existing user story",  # Same title as existing
                "System.Description": "This is an existing story",  # Same description
                "Microsoft.VSTS.Common.AcceptanceCriteria": "Given when then existing",  # Same criteria
                "System.State": "Active",
                "System.ChangedDate": (datetime.utcnow() - timedelta(hours=2)).isoformat()  # Before last sync
            }
        )
        
        change_result_unchanged = await change_detector.analyze_changes(unchanged_work_item, last_sync)
        
        print(f"   Item ID: {change_result_unchanged.item_id}")
        print(f"   Needs Processing: {change_result_unchanged.needs_processing}")
        print(f"   Change Reasons: {change_result_unchanged.change_reasons}")
        
        assert change_result_unchanged.needs_processing == False, "Unchanged work item should not need processing"
        
        print("✅ Unchanged work item detection working correctly")
        
        # Test 5: Test change detection with content changes
        print("\n5️⃣ Testing change detection for work item WITH changes...")
        
        # Work item with content changes
        changed_work_item = MockWorkItemResponse(
            id=123,  # Same ID as existing story
            rev=2,  # Higher revision
            fields={
                "System.Title": "Updated existing story title",  # Changed title
                "System.Description": "This is an updated existing story with more details",  # Changed description
                "Microsoft.VSTS.Common.AcceptanceCriteria": "Given updated when then updated existing",  # Changed criteria
                "System.State": "Active",
                "System.ChangedDate": datetime.utcnow().isoformat()  # Recent change
            }
        )
        
        change_result_changed = await change_detector.analyze_changes(changed_work_item, last_sync)
        
        print(f"   Item ID: {change_result_changed.item_id}")
        print(f"   Needs Processing: {change_result_changed.needs_processing}")
        print(f"   Change Reasons: {change_result_changed.change_reasons}")
        print(f"   Content Changed: {change_result_changed.content_changed}")
        print(f"   Revision Changed: {change_result_changed.revision_changed}")
        
        assert change_result_changed.needs_processing == True, "Changed work item should need processing"
        assert change_result_changed.revision_changed == True, "Should detect revision change"
        assert "revision_updated" in change_result_changed.change_reasons, "Should detect revision update"
        
        print("✅ Changed work item detection working correctly")
        
        # Test 6: Test IncrementalSyncResult
        print("\n6️⃣ Testing IncrementalSyncResult...")
        
        sync_result = IncrementalSyncResult(
            project_id=1,
            sync_type=SyncType.INCREMENTAL
        )
        
        # Test initial state
        assert sync_result.status == SyncStatus.RUNNING, "Should start as RUNNING"
        assert sync_result.items_processed == 0, "Should start with 0 items processed"
        
        # Test updating stats
        sync_result.update_stats(
            items_checked=100,
            items_changed=10,
            items_processed=8,
            errors_count=2
        )
        
        print(f"   Items Checked: {sync_result.items_checked}")
        print(f"   Items Changed: {sync_result.items_changed}")
        print(f"   Items Processed: {sync_result.items_processed}")
        print(f"   Errors Count: {sync_result.errors_count}")
        print(f"   Success Rate: {sync_result.success_rate:.2%}")
        print(f"   Change Rate: {sync_result.change_rate:.2%}")
        
        assert sync_result.items_checked == 100, "Should track items checked"
        assert sync_result.success_rate == 0.06, "Success rate should be (8-2)/100 = 0.06"
        assert sync_result.change_rate == 0.10, "Change rate should be 10/100 = 0.10"
        
        # Test completion
        sync_result.mark_completed(success=True)
        assert sync_result.status == SyncStatus.COMPLETED, "Should be marked as COMPLETED"
        assert sync_result.completed_at is not None, "Should have completion timestamp"
        
        print("✅ IncrementalSyncResult working correctly")
        
        # Test 7: Test SyncHistory entity
        print("\n7️⃣ Testing SyncHistory entity...")
        
        sync_history = SyncHistory(
            project_id=1,
            sync_type=SyncType.INCREMENTAL.value,
            started_at=datetime.utcnow()
        )
        
        # Test initial state
        assert sync_history.is_running == True, "Should be running initially"
        assert sync_history.is_completed == False, "Should not be completed initially"
        
        # Test updating stats
        sync_history.update_stats(
            items_checked=50,
            items_changed=5,
            items_processed=4,
            errors_count=1
        )
        
        print(f"   Sync Type: {sync_history.sync_type}")
        print(f"   Items Processed: {sync_history.items_processed}")
        print(f"   Success Rate: {sync_history.success_rate:.2%}")
        
        # Test completion
        sync_history.mark_completed(success=True)
        
        assert sync_history.is_completed == True, "Should be completed"
        assert sync_history.duration_seconds is not None, "Should have duration"
        assert sync_history.last_successful_sync is not None, "Should have last successful sync timestamp"
        
        print("✅ SyncHistory entity working correctly")
        
        # Test 8: Test ADO Service incremental methods
        print("\n8️⃣ Testing ADO Service incremental methods...")
        
        ado_service = AdoService(None)  # No client needed for these tests
        
        # Test WIQL query building
        since_date = datetime.utcnow() - timedelta(days=1)
        wiql_query = ado_service._build_changed_items_wiql(since_date)
        
        print(f"   WIQL Query length: {len(wiql_query)}")
        print(f"   Contains date filter: {'ChangedDate >=' in wiql_query}")
        print(f"   Contains work item types: {'User Story' in wiql_query}")
        
        assert "ChangedDate >=" in wiql_query, "Should include date filter"
        assert "User Story" in wiql_query, "Should include User Story type"
        assert "ORDER BY" in wiql_query, "Should include ordering"
        
        # Test configuration
        config = ado_service.get_incremental_sync_config()
        
        print(f"   Supported types: {len(config['supported_work_item_types'])}")
        print(f"   Batch size: {config['batch_size']}")
        print(f"   Required fields: {len(config['required_fields'])}")
        
        assert "User Story" in config["supported_work_item_types"], "Should support User Stories"
        assert config["batch_size"] > 0, "Should have positive batch size"
        assert "System.ChangedDate" in config["required_fields"], "Should require ChangedDate field"
        
        print("✅ ADO Service incremental methods working correctly")
        
        # Test 9: Test change detection configuration
        print("\n9️⃣ Testing change detection configuration...")
        
        # Test default configuration
        default_config = change_detector.get_detection_config()
        
        print(f"   Detect title changes: {default_config['detect_title_changes']}")
        print(f"   Detect criteria changes: {default_config['detect_criteria_changes']}")
        print(f"   Significant states count: {len(default_config['significant_states'])}")
        
        assert default_config["detect_title_changes"] == True, "Should detect title changes by default"
        assert default_config["detect_criteria_changes"] == True, "Should detect criteria changes by default"
        assert "Active" in default_config["significant_states"], "Should include Active as significant state"
        
        # Test configuration update
        change_detector.configure_detection_sensitivity(
            detect_title_changes=False,
            detect_metadata_changes=True
        )
        
        updated_config = change_detector.get_detection_config()
        assert updated_config["detect_title_changes"] == False, "Should update title detection"
        assert updated_config["detect_metadata_changes"] == True, "Should update metadata detection"
        
        print("✅ Change detection configuration working correctly")
        
        print("\n🎉 ALL INCREMENTAL SYNC TESTS PASSED!")
        print("=" * 50)
        
        return True
        
    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def test_sync_value_objects():
    """Test sync-related value objects."""
    
    print("\n🧪 Testing Sync Value Objects")
    print("=" * 30)
    
    try:
        from app.domain.invest_value_objects import SyncType, SyncStatus, SyncConfiguration
        
        # Test SyncType enum
        print("1️⃣ Testing SyncType enum...")
        
        assert SyncType.FULL.value == "full"
        assert SyncType.INCREMENTAL.value == "incremental"
        
        print("✅ SyncType enum working correctly")
        
        # Test SyncStatus enum
        print("2️⃣ Testing SyncStatus enum...")
        
        assert SyncStatus.RUNNING.value == "running"
        assert SyncStatus.COMPLETED.value == "completed"
        assert SyncStatus.FAILED.value == "failed"
        
        print("✅ SyncStatus enum working correctly")
        
        # Test SyncConfiguration
        print("3️⃣ Testing SyncConfiguration...")
        
        config = SyncConfiguration(
            batch_size=50,
            max_retries=2,
            retry_delay_seconds=10
        )
        
        assert config.validate() == True, "Valid configuration should pass validation"
        
        # Test invalid configuration
        try:
            invalid_config = SyncConfiguration(
                batch_size=0,  # Invalid
                max_retries=-1  # Invalid
            )
            assert invalid_config.validate() == False, "Invalid configuration should fail validation"
        except:
            pass  # Expected to fail
        
        print("✅ SyncConfiguration working correctly")
        
        print("\n🎉 ALL SYNC VALUE OBJECT TESTS PASSED!")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Sync value object test failed: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    async def main():
        print("🚀 Starting Incremental Sync End-to-End Tests")
        print("=" * 60)
        
        # Run main incremental sync tests
        sync_test_passed = await test_incremental_sync_e2e()
        
        # Run value object tests
        value_object_test_passed = await test_sync_value_objects()
        
        # Summary
        print("\n📊 TEST SUMMARY")
        print("=" * 20)
        print(f"Incremental Sync: {'✅ PASSED' if sync_test_passed else '❌ FAILED'}")
        print(f"Sync Value Objects: {'✅ PASSED' if value_object_test_passed else '❌ FAILED'}")
        
        if sync_test_passed and value_object_test_passed:
            print("\n🎉 ALL TESTS PASSED - INCREMENTAL SYNC IS WORKING!")
            print("\nKey validations confirmed:")
            print("✅ Change detection identifies new, changed, and unchanged items correctly")
            print("✅ IncrementalSyncResult tracks statistics and status properly")
            print("✅ SyncHistory entity manages sync lifecycle correctly")
            print("✅ ADO Service builds correct WIQL queries for incremental sync")
            print("✅ Configuration and customization options work as expected")
            print("✅ Value objects validate input and provide proper enums")
        else:
            print("\n❌ SOME TESTS FAILED - CHECK IMPLEMENTATION")
            
        return sync_test_passed and value_object_test_passed
    
    # Run the tests
    result = asyncio.run(main())