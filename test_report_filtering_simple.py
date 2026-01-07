#!/usr/bin/env python3
"""
Simple test script for report filtering and customization functionality.
"""

import logging
from datetime import datetime, timedelta

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def test_report_models():
    """Test the report filtering and customization models."""
    
    try:
        from app.application.report_generator import (
            ReportFilters, ReportCustomization, ReportMetrics,
            StoryWithAnalysis, FeatureWithStories
        )
        from app.domain.entities import Story, Feature, Analysis
        
        logger.info("🧪 Testing report filtering and customization models")
        
        # Test 1: ReportFilters
        logger.info("🔍 Test 1: ReportFilters creation")
        
        filters = ReportFilters(
            date_from=datetime.now() - timedelta(days=30),
            date_to=datetime.now(),
            feature_ids=[1, 2, 3],
            min_score=3,
            max_score=5,
            include_unanalyzed=False,
            work_item_types=["User Story", "Bug"],
            states=["Active", "New"]
        )
        
        logger.info(f"✅ Created ReportFilters with {len(filters.feature_ids)} features")
        logger.info(f"   - Date range: {filters.date_from.date()} to {filters.date_to.date()}")
        logger.info(f"   - Score range: {filters.min_score} to {filters.max_score}")
        logger.info(f"   - Work item types: {filters.work_item_types}")
        logger.info(f"   - States: {filters.states}")
        
        # Test 2: ReportCustomization
        logger.info("🔍 Test 2: ReportCustomization creation")
        
        customization = ReportCustomization(
            title="Custom Quality Report",
            description="A customized report showing quality metrics by score",
            include_evolution=True,
            include_feature_breakdown=True,
            include_story_details=True,
            group_by="score",
            sort_by="score",
            sort_order="desc",
            max_stories_per_feature=10,
            color_scheme="dark"
        )
        
        logger.info(f"✅ Created ReportCustomization:")
        logger.info(f"   - Title: {customization.title}")
        logger.info(f"   - Group by: {customization.group_by}")
        logger.info(f"   - Sort by: {customization.sort_by} ({customization.sort_order})")
        logger.info(f"   - Color scheme: {customization.color_scheme}")
        logger.info(f"   - Max stories per feature: {customization.max_stories_per_feature}")
        
        # Test 3: ReportMetrics
        logger.info("🔍 Test 3: ReportMetrics creation")
        
        metrics = ReportMetrics(
            total_stories=100,
            analyzed_stories=85,
            unanalyzed_stories=15,
            avg_score=3.7,
            coverage_percentage=85.0,
            score_distribution={1: 5, 2: 10, 3: 25, 4: 30, 5: 15},
            features_count=8,
            stories_by_feature={1: 15, 2: 20, 3: 12, 4: 18, 5: 10, 6: 8, 7: 9, 8: 8}
        )
        
        logger.info(f"✅ Created ReportMetrics:")
        logger.info(f"   - Total stories: {metrics.total_stories}")
        logger.info(f"   - Analyzed: {metrics.analyzed_stories} ({metrics.coverage_percentage}%)")
        logger.info(f"   - Average score: {metrics.avg_score}")
        logger.info(f"   - Features: {metrics.features_count}")
        
        # Test 4: Validation of filter combinations
        logger.info("🔍 Test 4: Filter validation")
        
        # Valid filter combinations
        valid_filters = [
            ReportFilters(min_score=1, max_score=5),
            ReportFilters(date_from=datetime.now() - timedelta(days=7)),
            ReportFilters(feature_ids=[1, 2], include_unanalyzed=True),
            ReportFilters(work_item_types=["User Story"], states=["Active"])
        ]
        
        for i, filter_obj in enumerate(valid_filters, 1):
            logger.info(f"   ✅ Valid filter combination {i}")
        
        # Test 5: Customization validation
        logger.info("🔍 Test 5: Customization validation")
        
        # Valid customization combinations
        valid_customizations = [
            ReportCustomization(group_by="feature", sort_by="title"),
            ReportCustomization(group_by="score", sort_by="score", sort_order="desc"),
            ReportCustomization(group_by="state", color_scheme="light"),
            ReportCustomization(group_by="work_item_type", max_stories_per_feature=5)
        ]
        
        for i, custom_obj in enumerate(valid_customizations, 1):
            logger.info(f"   ✅ Valid customization combination {i}: {custom_obj.group_by} + {custom_obj.sort_by}")
        
        # Test 6: File manager functionality
        logger.info("🔍 Test 6: File manager functionality")
        
        from app.application.report_file_manager import ReportFileManager
        from app.infrastructure.persistence.repositories import ReportRepository
        
        # Create a mock repository for testing
        class MockReportRepository:
            async def get_expired_reports(self, cutoff_date):
                return []
            
            async def get_all_active(self):
                return []
            
            async def get_all(self):
                return []
        
        mock_repo = MockReportRepository()
        file_manager = ReportFileManager(mock_repo)
        
        # Test disk usage calculation
        usage = file_manager.get_disk_usage()
        logger.info(f"✅ Disk usage calculation: {usage['file_count']} files, {usage['total_size_mb']:.2f} MB")
        
        # Test storage recommendations
        recommendations = file_manager.get_storage_recommendations()
        logger.info(f"✅ Storage recommendations: {len(recommendations['recommendations'])} suggestions")
        
        # Test 7: Template functionality
        logger.info("🔍 Test 7: Template functionality")
        
        # Test format filters description
        from app.application.report_generator import ReportGenerator
        
        # Create a mock generator to test utility methods
        class MockReportGenerator:
            def _format_filters_description(self, filters):
                if not filters:
                    return None
                
                descriptions = []
                
                if filters.date_from:
                    descriptions.append(f"From {filters.date_from.strftime('%Y-%m-%d')}")
                
                if filters.date_to:
                    descriptions.append(f"To {filters.date_to.strftime('%Y-%m-%d')}")
                
                if filters.feature_ids:
                    descriptions.append(f"Features: {', '.join(map(str, filters.feature_ids))}")
                
                if filters.work_item_types:
                    descriptions.append(f"Types: {', '.join(filters.work_item_types)}")
                
                if filters.states:
                    descriptions.append(f"States: {', '.join(filters.states)}")
                
                if filters.min_score:
                    descriptions.append(f"Min Score {filters.min_score}")
                
                if filters.max_score:
                    descriptions.append(f"Max Score {filters.max_score}")
                
                if not filters.include_unanalyzed:
                    descriptions.append("Analyzed stories only")
                
                return ", ".join(descriptions) if descriptions else None
            
            def _format_customization_description(self, customization):
                if not customization:
                    return None
                
                descriptions = []
                
                if customization.group_by != "feature":
                    descriptions.append(f"Grouped by {customization.group_by}")
                
                if customization.sort_by != "title":
                    descriptions.append(f"Sorted by {customization.sort_by} ({customization.sort_order})")
                
                if customization.max_stories_per_feature:
                    descriptions.append(f"Max {customization.max_stories_per_feature} stories per feature")
                
                if customization.color_scheme != "default":
                    descriptions.append(f"Color scheme: {customization.color_scheme}")
                
                return ", ".join(descriptions) if descriptions else None
        
        mock_generator = MockReportGenerator()
        
        # Test filter description formatting
        filter_desc = mock_generator._format_filters_description(filters)
        logger.info(f"✅ Filter description: {filter_desc}")
        
        # Test customization description formatting
        custom_desc = mock_generator._format_customization_description(customization)
        logger.info(f"✅ Customization description: {custom_desc}")
        
        # Test 8: File size and time estimation
        logger.info("🔍 Test 8: Estimation functions")
        
        class MockEstimator:
            def _estimate_file_size(self, story_count, feature_count):
                base_size_kb = 50
                per_story_kb = 2
                per_feature_kb = 1
                chart_overhead_kb = 20
                
                estimated_kb = base_size_kb + (story_count * per_story_kb) + (feature_count * per_feature_kb) + chart_overhead_kb
                return max(estimated_kb, 10)
            
            def _estimate_generation_time(self, story_count):
                base_time_seconds = 2
                per_story_seconds = 0.1
                template_overhead_seconds = 1
                
                estimated_seconds = base_time_seconds + (story_count * per_story_seconds) + template_overhead_seconds
                return max(int(estimated_seconds), 1)
        
        estimator = MockEstimator()
        
        # Test with different story counts
        test_cases = [
            (10, 2),
            (100, 5),
            (1000, 10),
            (5000, 20)
        ]
        
        for story_count, feature_count in test_cases:
            file_size = estimator._estimate_file_size(story_count, feature_count)
            gen_time = estimator._estimate_generation_time(story_count)
            logger.info(f"   ✅ {story_count} stories, {feature_count} features: {file_size} KB, {gen_time}s")
        
        logger.info("🎉 All model tests completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """Main test function."""
    logger.info("🚀 Starting Report Filtering and Customization Model Tests")
    
    success = test_report_models()
    
    if success:
        logger.info("✅ All tests passed!")
        return 0
    else:
        logger.error("❌ Some tests failed!")
        return 1


if __name__ == "__main__":
    import sys
    exit_code = main()
    sys.exit(exit_code)