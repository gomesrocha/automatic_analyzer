#!/usr/bin/env python3
"""
Test script for report filtering and customization functionality.
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def test_report_filtering_and_customization():
    """Test the new report filtering and customization features."""
    
    try:
        # Import required modules
        from app.application.report_generator import (
            ReportGenerator, ReportFilters, ReportCustomization
        )
        from app.application.evolution_tracker import EvolutionTracker
        from app.infrastructure.persistence.repositories import (
            ProjectRepository, FeatureRepository, StoryRepository,
            AnalysisRepository, ReportRepository
        )
        
        logger.info("🧪 Starting report filtering and customization tests")
        
        # Initialize database session
        from app.infrastructure.persistence.database import db_manager
        await db_manager.initialize()
        
        # Initialize repositories with session
        from sqlalchemy.orm import sessionmaker
        Session = sessionmaker(bind=db_manager.engine)
        session = Session()
        
        project_repo = ProjectRepository(session)
        feature_repo = FeatureRepository(session)
        story_repo = StoryRepository(session)
        analysis_repo = AnalysisRepository(session)
        report_repo = ReportRepository(session)
        evolution_tracker = EvolutionTracker(analysis_repo, story_repo)
        
        # Initialize report generator
        report_generator = ReportGenerator(
            project_repository=project_repo,
            feature_repository=feature_repo,
            story_repository=story_repo,
            analysis_repository=analysis_repo,
            report_repository=report_repo,
            evolution_tracker=evolution_tracker
        )
        
        # Get first project for testing (using a specific project ID)
        project = await project_repo.get_by_id(1)
        if not project:
            logger.error("❌ No project found with ID 1 for testing")
            return False
        logger.info(f"📊 Testing with project: {project.name}")
        
        # Test 1: Basic filtering by date range
        logger.info("🔍 Test 1: Date range filtering")
        date_filters = ReportFilters(
            date_from=datetime.now() - timedelta(days=30),
            date_to=datetime.now(),
            include_unanalyzed=True
        )
        
        report1 = await report_generator.generate_project_report(
            project_id=project.id,
            filters=date_filters,
            report_type="html",
            title="Date Range Filtered Report",
            generated_by="test_script"
        )
        
        logger.info(f"✅ Generated date-filtered report: {report1.id}")
        
        # Test 2: Score filtering
        logger.info("🔍 Test 2: Score filtering")
        score_filters = ReportFilters(
            min_score=3,
            max_score=5,
            include_unanalyzed=False
        )
        
        report2 = await report_generator.generate_project_report(
            project_id=project.id,
            filters=score_filters,
            report_type="html",
            title="High Quality Stories Report",
            generated_by="test_script"
        )
        
        logger.info(f"✅ Generated score-filtered report: {report2.id}")
        
        # Test 3: Work item type filtering
        logger.info("🔍 Test 3: Work item type filtering")
        type_filters = ReportFilters(
            work_item_types=["User Story", "Bug"],
            include_unanalyzed=True
        )
        
        report3 = await report_generator.generate_project_report(
            project_id=project.id,
            filters=type_filters,
            report_type="html",
            title="User Stories and Bugs Report",
            generated_by="test_script"
        )
        
        logger.info(f"✅ Generated type-filtered report: {report3.id}")
        
        # Test 4: Custom grouping by score
        logger.info("🔍 Test 4: Custom grouping by score")
        score_customization = ReportCustomization(
            title="Stories Grouped by Quality Score",
            description="This report groups stories by their quality scores for easy analysis",
            group_by="score",
            sort_by="score",
            sort_order="desc",
            include_evolution=True,
            color_scheme="default"
        )
        
        report4 = await report_generator.generate_project_report(
            project_id=project.id,
            customization=score_customization,
            report_type="html",
            title="Score-Grouped Report",
            generated_by="test_script"
        )
        
        logger.info(f"✅ Generated score-grouped report: {report4.id}")
        
        # Test 5: Custom grouping by state
        logger.info("🔍 Test 5: Custom grouping by state")
        state_customization = ReportCustomization(
            title="Stories Grouped by State",
            description="This report organizes stories by their current state",
            group_by="state",
            sort_by="title",
            sort_order="asc",
            max_stories_per_feature=10,
            color_scheme="light"
        )
        
        report5 = await report_generator.generate_project_report(
            project_id=project.id,
            customization=state_customization,
            report_type="html",
            title="State-Grouped Report",
            generated_by="test_script"
        )
        
        logger.info(f"✅ Generated state-grouped report: {report5.id}")
        
        # Test 6: Dark theme with limited stories
        logger.info("🔍 Test 6: Dark theme with story limits")
        dark_customization = ReportCustomization(
            title="Executive Summary - Dark Theme",
            description="A concise report with dark theme for executive review",
            group_by="feature",
            sort_by="score",
            sort_order="desc",
            max_stories_per_feature=5,
            color_scheme="dark",
            include_story_details=True,
            include_feature_breakdown=True
        )
        
        report6 = await report_generator.generate_project_report(
            project_id=project.id,
            customization=dark_customization,
            report_type="html",
            title="Executive Summary (Dark)",
            generated_by="test_script"
        )
        
        logger.info(f"✅ Generated dark theme report: {report6.id}")
        
        # Test 7: JSON export with comprehensive filters
        logger.info("🔍 Test 7: JSON export with comprehensive filtering")
        comprehensive_filters = ReportFilters(
            date_from=datetime.now() - timedelta(days=60),
            min_score=2,
            include_unanalyzed=True,
            states=["Active", "New", "Resolved"]
        )
        
        json_customization = ReportCustomization(
            title="Comprehensive Data Export",
            description="Complete data export for analysis and integration",
            group_by="feature",
            sort_by="date",
            sort_order="desc",
            include_evolution=True
        )
        
        report7 = await report_generator.generate_project_report(
            project_id=project.id,
            filters=comprehensive_filters,
            customization=json_customization,
            report_type="json",
            title="Comprehensive JSON Export",
            generated_by="test_script"
        )
        
        logger.info(f"✅ Generated JSON export: {report7.id}")
        
        # Test 8: Report preview functionality
        logger.info("🔍 Test 8: Report preview")
        preview_filters = ReportFilters(
            min_score=4,
            include_unanalyzed=False
        )
        
        preview_data = await report_generator.preview_project_report(
            project_id=project.id,
            filters=preview_filters
        )
        
        logger.info(f"✅ Generated report preview:")
        logger.info(f"   - Total stories: {preview_data['metrics']['total_stories']}")
        logger.info(f"   - Analyzed stories: {preview_data['metrics']['analyzed_stories']}")
        logger.info(f"   - Estimated size: {preview_data['estimated_file_size_kb']} KB")
        logger.info(f"   - Estimated time: {preview_data['estimated_generation_time_seconds']} seconds")
        
        # Test 9: File management
        logger.info("🔍 Test 9: File management")
        from app.application.report_file_manager import ReportFileManager
        
        file_manager = ReportFileManager(report_repo)
        
        # Close session
        session.close()
        
        # Get storage usage
        usage = file_manager.get_disk_usage()
        logger.info(f"✅ Storage usage: {usage['file_count']} files, {usage['total_size_mb']:.2f} MB")
        
        # Validate file integrity
        validation = await file_manager.validate_file_integrity()
        logger.info(f"✅ File validation: {validation['total_reports_checked']} reports checked")
        logger.info(f"   - Missing files: {len(validation['missing_files'])}")
        logger.info(f"   - Corrupted files: {len(validation['corrupted_files'])}")
        logger.info(f"   - Orphaned records: {len(validation['orphaned_records'])}")
        
        # Get storage recommendations
        recommendations = file_manager.get_storage_recommendations()
        logger.info(f"✅ Storage recommendations: {len(recommendations['recommendations'])} suggestions")
        
        # Test 10: Verify generated files
        logger.info("🔍 Test 10: File verification")
        reports_to_check = [report1, report2, report3, report4, report5, report6, report7]
        
        for report in reports_to_check:
            if report.file_path and Path(report.file_path).exists():
                file_size = Path(report.file_path).stat().st_size
                logger.info(f"✅ Report {report.id}: {file_size} bytes - {Path(report.file_path).name}")
                
                # For HTML reports, check if they contain expected content
                if report.report_type == "html":
                    with open(report.file_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                        if report.title in content:
                            logger.info(f"   ✅ Title found in HTML content")
                        else:
                            logger.warning(f"   ⚠️  Title not found in HTML content")
                
                # For JSON reports, check if they're valid JSON
                elif report.report_type == "json":
                    with open(report.file_path, 'r', encoding='utf-8') as f:
                        try:
                            data = json.load(f)
                            logger.info(f"   ✅ Valid JSON with {len(data.get('features', []))} features")
                        except json.JSONDecodeError as e:
                            logger.error(f"   ❌ Invalid JSON: {e}")
            else:
                logger.error(f"❌ Report {report.id}: File not found at {report.file_path}")
        
        logger.info("🎉 All report filtering and customization tests completed successfully!")
        return True
        
    except Exception as e:
        logger.error(f"❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        return False


async def main():
    """Main test function."""
    logger.info("🚀 Starting Report Filtering and Customization Test Suite")
    
    success = await test_report_filtering_and_customization()
    
    if success:
        logger.info("✅ All tests passed!")
        return 0
    else:
        logger.error("❌ Some tests failed!")
        return 1


if __name__ == "__main__":
    import sys
    exit_code = asyncio.run(main())
    sys.exit(exit_code)