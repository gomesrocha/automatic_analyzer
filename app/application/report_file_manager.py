"""Report file management service for organizing and cleaning up report files."""

import logging
import os
import shutil
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from app.domain.entities import Report
from app.infrastructure.persistence.repositories import ReportRepository
from app.settings.config import settings

logger = logging.getLogger(__name__)


class ReportFileManager:
    """Service for managing report files on disk."""
    
    def __init__(self, report_repository: ReportRepository):
        self.report_repository = report_repository
        self.output_dir = Path(settings.reports_output_dir)
        
        # Ensure output directory exists
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    async def cleanup_expired_reports(self, max_age_days: int = 30) -> Dict[str, int]:
        """Clean up expired reports and their files."""
        logger.info(f"Starting cleanup of reports older than {max_age_days} days")
        
        cutoff_date = datetime.utcnow() - timedelta(days=max_age_days)
        
        # Get expired reports from database
        expired_reports = await self.report_repository.get_expired_reports(cutoff_date)
        
        deleted_files = 0
        deleted_reports = 0
        freed_space_bytes = 0
        errors = []
        
        for report in expired_reports:
            try:
                # Delete file if exists
                if report.file_path and Path(report.file_path).exists():
                    file_size = Path(report.file_path).stat().st_size
                    Path(report.file_path).unlink()
                    deleted_files += 1
                    freed_space_bytes += file_size
                    logger.debug(f"Deleted report file: {report.file_path}")
                
                # Delete from database
                await self.report_repository.delete(report.id)
                deleted_reports += 1
                
            except Exception as e:
                error_msg = f"Failed to delete report {report.id}: {e}"
                errors.append(error_msg)
                logger.error(error_msg)
        
        # Clean up orphaned files (files without database records)
        orphaned_files = await self._cleanup_orphaned_files()
        
        result = {
            "deleted_reports": deleted_reports,
            "deleted_files": deleted_files,
            "orphaned_files_deleted": orphaned_files["deleted"],
            "freed_space_bytes": freed_space_bytes + orphaned_files["freed_space"],
            "errors": errors
        }
        
        logger.info(
            f"Cleanup completed: {deleted_reports} reports, {deleted_files} files, "
            f"{orphaned_files['deleted']} orphaned files, "
            f"{freed_space_bytes / 1024 / 1024:.2f} MB freed"
        )
        
        return result
    
    async def _cleanup_orphaned_files(self) -> Dict[str, int]:
        """Clean up files that don't have corresponding database records."""
        logger.debug("Cleaning up orphaned report files")
        
        deleted_count = 0
        freed_space = 0
        
        # Get all report files in output directory
        report_files = list(self.output_dir.glob("project_*_report_*.html"))
        report_files.extend(list(self.output_dir.glob("project_*_report_*.json")))
        
        # Get all file paths from database
        db_file_paths = set()
        all_reports = await self.report_repository.get_all_active()
        for report in all_reports:
            if report.file_path:
                db_file_paths.add(Path(report.file_path).resolve())
        
        # Delete orphaned files
        for file_path in report_files:
            if file_path.resolve() not in db_file_paths:
                try:
                    file_size = file_path.stat().st_size
                    file_path.unlink()
                    deleted_count += 1
                    freed_space += file_size
                    logger.debug(f"Deleted orphaned file: {file_path}")
                except Exception as e:
                    logger.warning(f"Failed to delete orphaned file {file_path}: {e}")
        
        return {"deleted": deleted_count, "freed_space": freed_space}
    
    def get_disk_usage(self) -> Dict[str, int]:
        """Get disk usage statistics for report files."""
        total_size = 0
        file_count = 0
        
        for file_path in self.output_dir.rglob("*"):
            if file_path.is_file():
                total_size += file_path.stat().st_size
                file_count += 1
        
        return {
            "total_size_bytes": total_size,
            "total_size_mb": total_size / 1024 / 1024,
            "file_count": file_count,
            "directory": str(self.output_dir)
        }
    
    def organize_files_by_date(self) -> Dict[str, int]:
        """Organize report files into date-based subdirectories."""
        logger.info("Organizing report files by date")
        
        moved_files = 0
        errors = []
        
        # Get all report files in root output directory
        report_files = list(self.output_dir.glob("project_*_report_*.html"))
        report_files.extend(list(self.output_dir.glob("project_*_report_*.json")))
        
        for file_path in report_files:
            try:
                # Extract date from filename (format: project_X_report_YYYYMMDD_HHMMSS.ext)
                filename = file_path.name
                parts = filename.split("_")
                
                if len(parts) >= 4:
                    date_part = parts[3]  # YYYYMMDD
                    if len(date_part) == 8 and date_part.isdigit():
                        year = date_part[:4]
                        month = date_part[4:6]
                        
                        # Create year/month directory
                        target_dir = self.output_dir / year / month
                        target_dir.mkdir(parents=True, exist_ok=True)
                        
                        # Move file
                        target_path = target_dir / filename
                        if not target_path.exists():
                            shutil.move(str(file_path), str(target_path))
                            moved_files += 1
                            logger.debug(f"Moved {filename} to {target_dir}")
                        
            except Exception as e:
                error_msg = f"Failed to organize file {file_path}: {e}"
                errors.append(error_msg)
                logger.warning(error_msg)
        
        logger.info(f"File organization completed: {moved_files} files moved")
        
        return {
            "moved_files": moved_files,
            "errors": errors
        }
    
    async def validate_file_integrity(self) -> Dict[str, List]:
        """Validate integrity of report files and database records."""
        logger.info("Validating report file integrity")
        
        missing_files = []
        corrupted_files = []
        orphaned_records = []
        
        # Check all reports in database
        all_reports = await self.report_repository.get_all()
        
        for report in all_reports:
            if report.file_path:
                file_path = Path(report.file_path)
                
                # Check if file exists
                if not file_path.exists():
                    missing_files.append({
                        "report_id": report.id,
                        "file_path": str(file_path),
                        "project_id": report.project_id
                    })
                    continue
                
                # Check file size consistency
                actual_size = file_path.stat().st_size
                if report.file_size_bytes and abs(actual_size - report.file_size_bytes) > 1024:  # Allow 1KB difference
                    corrupted_files.append({
                        "report_id": report.id,
                        "file_path": str(file_path),
                        "expected_size": report.file_size_bytes,
                        "actual_size": actual_size
                    })
                
                # Check if file is readable
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        f.read(100)  # Read first 100 characters
                except Exception as e:
                    corrupted_files.append({
                        "report_id": report.id,
                        "file_path": str(file_path),
                        "error": str(e)
                    })
            else:
                # Report without file path
                orphaned_records.append({
                    "report_id": report.id,
                    "project_id": report.project_id,
                    "status": report.status
                })
        
        result = {
            "missing_files": missing_files,
            "corrupted_files": corrupted_files,
            "orphaned_records": orphaned_records,
            "total_reports_checked": len(all_reports)
        }
        
        logger.info(
            f"File integrity validation completed: "
            f"{len(missing_files)} missing files, "
            f"{len(corrupted_files)} corrupted files, "
            f"{len(orphaned_records)} orphaned records"
        )
        
        return result
    
    async def repair_file_issues(self, validation_result: Dict) -> Dict[str, int]:
        """Attempt to repair file integrity issues."""
        logger.info("Attempting to repair file integrity issues")
        
        repaired_count = 0
        failed_repairs = []
        
        # Remove orphaned database records
        for orphaned in validation_result["orphaned_records"]:
            try:
                await self.report_repository.delete(orphaned["report_id"])
                repaired_count += 1
                logger.debug(f"Removed orphaned record: {orphaned['report_id']}")
            except Exception as e:
                failed_repairs.append(f"Failed to remove orphaned record {orphaned['report_id']}: {e}")
        
        # Mark reports with missing files as failed
        for missing in validation_result["missing_files"]:
            try:
                await self.report_repository.update_report_status(
                    missing["report_id"],
                    "failed",
                    error_message="Report file not found"
                )
                repaired_count += 1
                logger.debug(f"Marked report as failed: {missing['report_id']}")
            except Exception as e:
                failed_repairs.append(f"Failed to update report status {missing['report_id']}: {e}")
        
        return {
            "repaired_count": repaired_count,
            "failed_repairs": failed_repairs
        }
    
    def get_storage_recommendations(self) -> Dict[str, any]:
        """Get recommendations for storage optimization."""
        usage = self.get_disk_usage()
        
        recommendations = []
        
        # Check if storage is getting full (>1GB)
        if usage["total_size_bytes"] > 1024 * 1024 * 1024:
            recommendations.append({
                "type": "cleanup",
                "priority": "high",
                "message": "Storage usage is high. Consider cleaning up old reports.",
                "action": "Run cleanup with shorter retention period"
            })
        
        # Check file count
        if usage["file_count"] > 1000:
            recommendations.append({
                "type": "organization",
                "priority": "medium",
                "message": "Large number of files. Consider organizing by date.",
                "action": "Run file organization to create date-based folders"
            })
        
        # Check for very old files
        old_files = []
        cutoff_date = datetime.now() - timedelta(days=90)
        
        for file_path in self.output_dir.rglob("*"):
            if file_path.is_file():
                file_time = datetime.fromtimestamp(file_path.stat().st_mtime)
                if file_time < cutoff_date:
                    old_files.append(file_path)
        
        if old_files:
            recommendations.append({
                "type": "cleanup",
                "priority": "low",
                "message": f"Found {len(old_files)} files older than 90 days.",
                "action": "Consider cleaning up old files"
            })
        
        return {
            "current_usage": usage,
            "recommendations": recommendations,
            "old_files_count": len(old_files) if 'old_files' in locals() else 0
        }