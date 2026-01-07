"""
Configuration validation service for ADO Sync Analyzer V2.
"""

import logging
import os
import psutil
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from enum import Enum

from app.settings.config import settings

logger = logging.getLogger(__name__)


class ValidationLevel(str, Enum):
    """Validation severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class ValidationResult:
    """Result of a configuration validation check."""
    component: str
    check: str
    level: ValidationLevel
    status: bool
    message: str
    details: Optional[Dict[str, Any]] = None


class ConfigValidator:
    """Service for validating system configuration and dependencies."""
    
    def __init__(self):
        self.results: List[ValidationResult] = []
    
    def validate_all(self) -> List[ValidationResult]:
        """Run all validation checks."""
        logger.info("Starting comprehensive configuration validation")
        
        self.results = []
        
        # Core validations
        self._validate_directories()
        self._validate_llm_configuration()
        self._validate_database_configuration()
        self._validate_report_templates()
        self._validate_system_resources()
        self._validate_dependencies()
        self._validate_security_settings()
        self._validate_feature_compatibility()
        
        # Log summary
        self._log_validation_summary()
        
        return self.results
    
    def _validate_directories(self):
        """Validate required directories exist and are writable."""
        logger.debug("Validating directory structure")
        
        required_dirs = [
            (settings.reports_output_dir, "Reports output directory"),
            (settings.reports_template_dir, "Report templates directory"),
            (settings.migration_backup_dir, "Migration backup directory"),
            ("./data", "Data directory"),
            ("./logs", "Logs directory"),
        ]
        
        for dir_path, description in required_dirs:
            path = Path(dir_path)
            
            if not path.exists():
                try:
                    path.mkdir(parents=True, exist_ok=True)
                    self._add_result(
                        "directories", f"create_{description.lower().replace(' ', '_')}",
                        ValidationLevel.INFO, True,
                        f"Created missing directory: {dir_path}"
                    )
                except Exception as e:
                    self._add_result(
                        "directories", f"create_{description.lower().replace(' ', '_')}",
                        ValidationLevel.ERROR, False,
                        f"Failed to create {description}: {e}",
                        {"path": str(path), "error": str(e)}
                    )
                    continue
            
            # Check if directory is writable
            if path.exists():
                try:
                    test_file = path / ".write_test"
                    test_file.touch()
                    test_file.unlink()
                    
                    self._add_result(
                        "directories", f"writable_{description.lower().replace(' ', '_')}",
                        ValidationLevel.INFO, True,
                        f"{description} is writable: {dir_path}"
                    )
                except Exception as e:
                    self._add_result(
                        "directories", f"writable_{description.lower().replace(' ', '_')}",
                        ValidationLevel.ERROR, False,
                        f"{description} is not writable: {e}",
                        {"path": str(path), "error": str(e)}
                    )
    
    def _validate_llm_configuration(self):
        """Validate LLM model and configuration."""
        logger.debug("Validating LLM configuration")
        
        # Check model file existence
        model_path = Path(settings.llm_model_path)
        
        if not model_path.exists():
            self._add_result(
                "llm", "model_file_exists",
                ValidationLevel.ERROR, False,
                f"LLM model file not found: {settings.llm_model_path}. System will attempt Ollama fallback.",
                {
                    "model_path": settings.llm_model_path,
                    "suggestion": "Download the model file or update LLM_MODEL_PATH",
                    "fallback_available": "Ollama fallback will be attempted",
                    "graceful_degradation": True
                }
            )
        else:
            # Check model file size
            file_size = model_path.stat().st_size
            file_size_mb = file_size / (1024 * 1024)
            
            if file_size_mb < 100:
                self._add_result(
                    "llm", "model_file_size",
                    ValidationLevel.WARNING, False,
                    f"LLM model file seems too small: {file_size_mb:.1f}MB",
                    {"file_size_mb": file_size_mb}
                )
            else:
                self._add_result(
                    "llm", "model_file_size",
                    ValidationLevel.INFO, True,
                    f"LLM model file size OK: {file_size_mb:.1f}MB",
                    {"file_size_mb": file_size_mb}
                )
            
            # Check file extension
            if not model_path.suffix.lower() == '.gguf':
                self._add_result(
                    "llm", "model_file_format",
                    ValidationLevel.WARNING, False,
                    f"LLM model file should have .gguf extension: {model_path.suffix}",
                    {"file_extension": model_path.suffix}
                )
            else:
                self._add_result(
                    "llm", "model_file_format",
                    ValidationLevel.INFO, True,
                    "LLM model file format is correct (.gguf)"
                )
        
        # Validate LLM configuration parameters
        if settings.llm_context_length < 1024:
            self._add_result(
                "llm", "context_length",
                ValidationLevel.WARNING, False,
                f"LLM context length is very low: {settings.llm_context_length}",
                {"context_length": settings.llm_context_length}
            )
        
        if settings.llm_threads > psutil.cpu_count():
            self._add_result(
                "llm", "thread_count",
                ValidationLevel.WARNING, False,
                f"LLM thread count ({settings.llm_threads}) exceeds CPU count ({psutil.cpu_count()})",
                {"llm_threads": settings.llm_threads, "cpu_count": psutil.cpu_count()}
            )
        
        # Check memory requirements
        available_memory_gb = psutil.virtual_memory().available / (1024**3)
        if settings.llm_memory_limit_gb > available_memory_gb:
            self._add_result(
                "llm", "memory_limit",
                ValidationLevel.WARNING, False,
                f"LLM memory limit ({settings.llm_memory_limit_gb}GB) exceeds available memory ({available_memory_gb:.1f}GB). System will attempt graceful degradation.",
                {
                    "llm_memory_limit_gb": settings.llm_memory_limit_gb,
                    "available_memory_gb": available_memory_gb,
                    "graceful_degradation": "Will attempt to use Ollama fallback or reduce memory usage"
                }
            )
    
    def _validate_database_configuration(self):
        """Validate database configuration and connectivity."""
        logger.debug("Validating database configuration")
        
        db_url = settings.database_url
        
        # Check database URL format
        if not db_url:
            self._add_result(
                "database", "url_configured",
                ValidationLevel.CRITICAL, False,
                "Database URL is not configured"
            )
            return
        
        # Validate SQLite specific settings
        if db_url.startswith("sqlite"):
            db_path = db_url.replace("sqlite:///", "").replace("sqlite://", "")
            db_file = Path(db_path)
            
            # Check if database directory exists
            if not db_file.parent.exists():
                try:
                    db_file.parent.mkdir(parents=True, exist_ok=True)
                    self._add_result(
                        "database", "sqlite_directory",
                        ValidationLevel.INFO, True,
                        f"Created SQLite database directory: {db_file.parent}"
                    )
                except Exception as e:
                    self._add_result(
                        "database", "sqlite_directory",
                        ValidationLevel.ERROR, False,
                        f"Failed to create SQLite database directory: {e}",
                        {"path": str(db_file.parent), "error": str(e)}
                    )
            
            # Check if database file is writable (if it exists)
            if db_file.exists():
                if not os.access(db_file, os.W_OK):
                    self._add_result(
                        "database", "sqlite_writable",
                        ValidationLevel.ERROR, False,
                        f"SQLite database file is not writable: {db_file}",
                        {"path": str(db_file)}
                    )
                else:
                    self._add_result(
                        "database", "sqlite_writable",
                        ValidationLevel.INFO, True,
                        "SQLite database file is writable"
                    )
        
        # Validate PostgreSQL specific settings
        elif db_url.startswith("postgresql"):
            if settings.is_production and db_url.startswith("sqlite"):
                self._add_result(
                    "database", "production_database",
                    ValidationLevel.WARNING, False,
                    "Using SQLite in production environment, consider PostgreSQL"
                )
            else:
                self._add_result(
                    "database", "production_database",
                    ValidationLevel.INFO, True,
                    "Using PostgreSQL database (recommended for production)"
                )
    
    def _validate_report_templates(self):
        """Validate report templates exist and are valid."""
        logger.debug("Validating report templates")
        
        template_dir = Path(settings.reports_template_dir)
        
        if not template_dir.exists():
            self._add_result(
                "templates", "directory_exists",
                ValidationLevel.CRITICAL, False,
                f"Report templates directory not found: {template_dir}",
                {"template_dir": str(template_dir)}
            )
            return
        
        # Check for required templates
        required_templates = [
            "project_report.html"
        ]
        
        # Optional templates (for graceful degradation)
        optional_templates = [
            "base.html",  # Template inheritance
            "feature_analysis.html",  # Feature-specific reports
            "evolution_tracking.html",  # Evolution reports
            "executive_dashboard.html"  # Dashboard reports
        ]
        
        for template_name in required_templates:
            template_path = template_dir / template_name
            
            if not template_path.exists():
                self._add_result(
                    "templates", f"template_{template_name}",
                    ValidationLevel.ERROR, False,
                    f"Required template not found: {template_name}",
                    {"template_path": str(template_path)}
                )
            else:
                # Basic template validation
                try:
                    content = template_path.read_text(encoding='utf-8')
                    
                    # Check for basic HTML structure
                    if template_name.endswith('.html'):
                        if '<html' not in content.lower():
                            self._add_result(
                                "templates", f"template_{template_name}_structure",
                                ValidationLevel.WARNING, False,
                                f"Template {template_name} may not have proper HTML structure"
                            )
                        else:
                            self._add_result(
                                "templates", f"template_{template_name}_structure",
                                ValidationLevel.INFO, True,
                                f"Template {template_name} has proper HTML structure"
                            )
                    
                    self._add_result(
                        "templates", f"template_{template_name}",
                        ValidationLevel.INFO, True,
                        f"Template found and readable: {template_name}",
                        {"size_bytes": len(content)}
                    )
                    
                except Exception as e:
                    self._add_result(
                        "templates", f"template_{template_name}_readable",
                        ValidationLevel.ERROR, False,
                        f"Failed to read template {template_name}: {e}",
                        {"error": str(e)}
                    )
        
        # Check optional templates for graceful degradation
        for template_name in optional_templates:
            template_path = template_dir / template_name
            
            if not template_path.exists():
                self._add_result(
                    "templates", f"optional_template_{template_name}",
                    ValidationLevel.INFO, False,
                    f"Optional template not found: {template_name} (graceful degradation will be used)",
                    {"template_path": str(template_path), "optional": True}
                )
            else:
                try:
                    content = template_path.read_text(encoding='utf-8')
                    self._add_result(
                        "templates", f"optional_template_{template_name}",
                        ValidationLevel.INFO, True,
                        f"Optional template available: {template_name}",
                        {"size_bytes": len(content), "optional": True}
                    )
                except Exception as e:
                    self._add_result(
                        "templates", f"optional_template_{template_name}_readable",
                        ValidationLevel.WARNING, False,
                        f"Optional template {template_name} exists but cannot be read: {e}",
                        {"error": str(e), "optional": True}
                    )
    
    def _validate_system_resources(self):
        """Validate system resources meet requirements."""
        logger.debug("Validating system resources")
        
        # Check available memory
        memory = psutil.virtual_memory()
        available_gb = memory.available / (1024**3)
        total_gb = memory.total / (1024**3)
        
        min_memory_gb = 2.0  # Minimum recommended memory
        recommended_memory_gb = 4.0  # Recommended memory for LLM
        
        if available_gb < min_memory_gb:
            self._add_result(
                "resources", "memory_available",
                ValidationLevel.ERROR, False,
                f"Insufficient available memory: {available_gb:.1f}GB (minimum: {min_memory_gb}GB)",
                {
                    "available_gb": available_gb,
                    "total_gb": total_gb,
                    "minimum_gb": min_memory_gb
                }
            )
        elif available_gb < recommended_memory_gb:
            self._add_result(
                "resources", "memory_available",
                ValidationLevel.WARNING, False,
                f"Low available memory: {available_gb:.1f}GB (recommended: {recommended_memory_gb}GB)",
                {
                    "available_gb": available_gb,
                    "total_gb": total_gb,
                    "recommended_gb": recommended_memory_gb
                }
            )
        else:
            self._add_result(
                "resources", "memory_available",
                ValidationLevel.INFO, True,
                f"Sufficient memory available: {available_gb:.1f}GB",
                {"available_gb": available_gb, "total_gb": total_gb}
            )
        
        # Check disk space
        disk = psutil.disk_usage('.')
        available_gb = disk.free / (1024**3)
        total_gb = disk.total / (1024**3)
        
        min_disk_gb = 1.0  # Minimum disk space
        
        if available_gb < min_disk_gb:
            self._add_result(
                "resources", "disk_space",
                ValidationLevel.ERROR, False,
                f"Insufficient disk space: {available_gb:.1f}GB (minimum: {min_disk_gb}GB)",
                {
                    "available_gb": available_gb,
                    "total_gb": total_gb,
                    "minimum_gb": min_disk_gb
                }
            )
        else:
            self._add_result(
                "resources", "disk_space",
                ValidationLevel.INFO, True,
                f"Sufficient disk space: {available_gb:.1f}GB",
                {"available_gb": available_gb, "total_gb": total_gb}
            )
        
        # Check CPU count
        cpu_count = psutil.cpu_count()
        min_cpu_count = 2
        
        if cpu_count < min_cpu_count:
            self._add_result(
                "resources", "cpu_count",
                ValidationLevel.WARNING, False,
                f"Low CPU count: {cpu_count} (recommended: {min_cpu_count}+)",
                {"cpu_count": cpu_count, "recommended": min_cpu_count}
            )
        else:
            self._add_result(
                "resources", "cpu_count",
                ValidationLevel.INFO, True,
                f"Sufficient CPU cores: {cpu_count}",
                {"cpu_count": cpu_count}
            )
    
    def _validate_dependencies(self):
        """Validate required dependencies are available."""
        logger.debug("Validating dependencies")
        
        # Check Python version
        import sys
        python_version = sys.version_info
        min_python = (3, 11)
        
        if python_version < min_python:
            self._add_result(
                "dependencies", "python_version",
                ValidationLevel.ERROR, False,
                f"Python version {python_version.major}.{python_version.minor} is too old (minimum: {min_python[0]}.{min_python[1]})",
                {
                    "current_version": f"{python_version.major}.{python_version.minor}.{python_version.micro}",
                    "minimum_version": f"{min_python[0]}.{min_python[1]}"
                }
            )
        else:
            self._add_result(
                "dependencies", "python_version",
                ValidationLevel.INFO, True,
                f"Python version OK: {python_version.major}.{python_version.minor}.{python_version.micro}"
            )
        
        # Check critical imports
        critical_imports = [
            ("fastapi", "FastAPI framework"),
            ("sqlalchemy", "Database ORM"),
            ("jinja2", "Template engine"),
            ("pydantic", "Data validation"),
        ]
        
        for module_name, description in critical_imports:
            try:
                __import__(module_name)
                self._add_result(
                    "dependencies", f"import_{module_name}",
                    ValidationLevel.INFO, True,
                    f"{description} is available"
                )
            except ImportError as e:
                self._add_result(
                    "dependencies", f"import_{module_name}",
                    ValidationLevel.CRITICAL, False,
                    f"{description} is not available: {e}",
                    {"module": module_name, "error": str(e)}
                )
        
        # Check optional imports
        optional_imports = [
            ("llama_cpp", "Local LLM support"),
            ("redis", "Redis cache support"),
        ]
        
        for module_name, description in optional_imports:
            try:
                __import__(module_name)
                self._add_result(
                    "dependencies", f"optional_{module_name}",
                    ValidationLevel.INFO, True,
                    f"{description} is available"
                )
            except ImportError:
                self._add_result(
                    "dependencies", f"optional_{module_name}",
                    ValidationLevel.WARNING, False,
                    f"{description} is not available (optional)",
                    {"module": module_name}
                )
    
    def _validate_security_settings(self):
        """Validate security configuration."""
        logger.debug("Validating security settings")
        
        # Check secret key
        if settings.secret_key == "dev-secret-key-change-in-production":
            if settings.is_production:
                self._add_result(
                    "security", "secret_key",
                    ValidationLevel.CRITICAL, False,
                    "Using default secret key in production environment"
                )
            else:
                self._add_result(
                    "security", "secret_key",
                    ValidationLevel.WARNING, False,
                    "Using default secret key (OK for development)"
                )
        else:
            if len(settings.secret_key) < 32:
                self._add_result(
                    "security", "secret_key_length",
                    ValidationLevel.WARNING, False,
                    f"Secret key is short: {len(settings.secret_key)} characters (recommended: 32+)"
                )
            else:
                self._add_result(
                    "security", "secret_key",
                    ValidationLevel.INFO, True,
                    "Secret key is properly configured"
                )
        
        # Check CORS settings
        if "*" in settings.allow_origins and settings.is_production:
            self._add_result(
                "security", "cors_origins",
                ValidationLevel.WARNING, False,
                "CORS allows all origins in production environment"
            )
        else:
            self._add_result(
                "security", "cors_origins",
                ValidationLevel.INFO, True,
                "CORS origins are properly configured"
            )
    
    def _validate_feature_compatibility(self):
        """Validate feature compatibility and configuration."""
        logger.debug("Validating feature compatibility")
        
        # Check cache configuration
        if settings.cache_enabled and settings.cache_type == "redis":
            if not settings.cache_redis_url:
                self._add_result(
                    "features", "redis_cache_config",
                    ValidationLevel.ERROR, False,
                    "Redis cache enabled but no Redis URL configured"
                )
            else:
                self._add_result(
                    "features", "redis_cache_config",
                    ValidationLevel.INFO, True,
                    "Redis cache properly configured"
                )
        
        # Check background tasks configuration
        if settings.background_tasks_max_concurrent > 20:
            self._add_result(
                "features", "background_tasks_limit",
                ValidationLevel.WARNING, False,
                f"Very high background task limit: {settings.background_tasks_max_concurrent}"
            )
        
        # Check evolution configuration
        if settings.evolution_max_versions_per_story > 200:
            self._add_result(
                "features", "evolution_versions_limit",
                ValidationLevel.WARNING, False,
                f"Very high evolution versions limit: {settings.evolution_max_versions_per_story}"
            )
        
        # Check graceful degradation capabilities
        self._validate_graceful_degradation()
    
    def _validate_graceful_degradation(self):
        """Validate graceful degradation capabilities for missing components."""
        logger.debug("Validating graceful degradation capabilities")
        
        degradation_score = 0
        max_score = 0
        
        # Check LLM fallback capabilities
        max_score += 1
        model_path = Path(settings.llm_model_path)
        if model_path.exists():
            degradation_score += 1
            self._add_result(
                "degradation", "llm_primary_available",
                ValidationLevel.INFO, True,
                "Primary LLM model available"
            )
        else:
            # Check if Ollama fallback is configured
            if settings.ollama_base_url and settings.ollama_model:
                self._add_result(
                    "degradation", "llm_fallback_configured",
                    ValidationLevel.INFO, True,
                    f"LLM fallback configured: Ollama at {settings.ollama_base_url} with model {settings.ollama_model}"
                )
            else:
                self._add_result(
                    "degradation", "llm_fallback_configured",
                    ValidationLevel.WARNING, False,
                    "No LLM fallback configured. System may not be able to perform analysis."
                )
        
        # Check report template fallbacks
        max_score += 1
        template_dir = Path(settings.reports_template_dir)
        required_template = template_dir / "project_report.html"
        
        if required_template.exists():
            degradation_score += 1
            self._add_result(
                "degradation", "report_templates_available",
                ValidationLevel.INFO, True,
                "Primary report templates available"
            )
        else:
            self._add_result(
                "degradation", "report_templates_fallback",
                ValidationLevel.WARNING, False,
                "Primary report templates missing. System will use basic text-based reports."
            )
        
        # Check cache fallback
        max_score += 1
        if settings.cache_enabled:
            if settings.cache_type == "redis" and settings.cache_redis_url:
                degradation_score += 1
                self._add_result(
                    "degradation", "cache_primary_available",
                    ValidationLevel.INFO, True,
                    "Primary cache (Redis) available"
                )
            elif settings.cache_type == "memory":
                degradation_score += 0.5  # Memory cache is less robust but available
                self._add_result(
                    "degradation", "cache_fallback_available",
                    ValidationLevel.INFO, True,
                    "Fallback cache (memory) available"
                )
            else:
                self._add_result(
                    "degradation", "cache_fallback_disabled",
                    ValidationLevel.INFO, True,
                    "Cache disabled. System will operate without caching (reduced performance)."
                )
        else:
            self._add_result(
                "degradation", "cache_disabled",
                ValidationLevel.INFO, True,
                "Cache disabled by configuration"
            )
        
        # Check database fallback
        max_score += 1
        if settings.database_url.startswith("sqlite"):
            degradation_score += 0.8  # SQLite is less robust but functional
            self._add_result(
                "degradation", "database_sqlite",
                ValidationLevel.INFO, True,
                "Using SQLite database (suitable for development/small deployments)"
            )
        elif settings.database_url.startswith("postgresql"):
            degradation_score += 1
            self._add_result(
                "degradation", "database_postgresql",
                ValidationLevel.INFO, True,
                "Using PostgreSQL database (production-ready)"
            )
        else:
            self._add_result(
                "degradation", "database_unknown",
                ValidationLevel.WARNING, False,
                f"Unknown database type: {settings.database_url.split('://')[0]}"
            )
        
        # Calculate overall degradation capability
        degradation_percentage = (degradation_score / max_score) * 100 if max_score > 0 else 0
        
        if degradation_percentage >= 80:
            self._add_result(
                "degradation", "overall_capability",
                ValidationLevel.INFO, True,
                f"Excellent graceful degradation capability: {degradation_percentage:.1f}%",
                {"degradation_score": degradation_score, "max_score": max_score}
            )
        elif degradation_percentage >= 60:
            self._add_result(
                "degradation", "overall_capability",
                ValidationLevel.INFO, True,
                f"Good graceful degradation capability: {degradation_percentage:.1f}%",
                {"degradation_score": degradation_score, "max_score": max_score}
            )
        elif degradation_percentage >= 40:
            self._add_result(
                "degradation", "overall_capability",
                ValidationLevel.WARNING, False,
                f"Limited graceful degradation capability: {degradation_percentage:.1f}%",
                {"degradation_score": degradation_score, "max_score": max_score}
            )
        else:
            self._add_result(
                "degradation", "overall_capability",
                ValidationLevel.ERROR, False,
                f"Poor graceful degradation capability: {degradation_percentage:.1f}%. System may not function properly with missing components.",
                {"degradation_score": degradation_score, "max_score": max_score}
            )
    
    def _add_result(self, component: str, check: str, level: ValidationLevel, 
                   status: bool, message: str, details: Optional[Dict[str, Any]] = None):
        """Add a validation result."""
        result = ValidationResult(
            component=component,
            check=check,
            level=level,
            status=status,
            message=message,
            details=details
        )
        self.results.append(result)
    
    def _log_validation_summary(self):
        """Log validation summary."""
        total = len(self.results)
        passed = sum(1 for r in self.results if r.status)
        failed = total - passed
        
        # Count by level
        critical = sum(1 for r in self.results if r.level == ValidationLevel.CRITICAL and not r.status)
        errors = sum(1 for r in self.results if r.level == ValidationLevel.ERROR and not r.status)
        warnings = sum(1 for r in self.results if r.level == ValidationLevel.WARNING and not r.status)
        
        logger.info(
            f"Configuration validation completed: {passed}/{total} checks passed",
            extra={
                "total_checks": total,
                "passed": passed,
                "failed": failed,
                "critical_issues": critical,
                "errors": errors,
                "warnings": warnings
            }
        )
        
        # Log critical issues
        for result in self.results:
            if result.level == ValidationLevel.CRITICAL and not result.status:
                logger.critical(f"CRITICAL: {result.component}.{result.check}: {result.message}")
            elif result.level == ValidationLevel.ERROR and not result.status:
                logger.error(f"ERROR: {result.component}.{result.check}: {result.message}")
    
    def get_summary(self) -> Dict[str, Any]:
        """Get validation summary."""
        total = len(self.results)
        passed = sum(1 for r in self.results if r.status)
        failed = total - passed
        
        # Count by level
        level_counts = {}
        for level in ValidationLevel:
            level_counts[level.value] = sum(
                1 for r in self.results 
                if r.level == level and not r.status
            )
        
        # Count by component
        component_counts = {}
        for result in self.results:
            if result.component not in component_counts:
                component_counts[result.component] = {"passed": 0, "failed": 0}
            
            if result.status:
                component_counts[result.component]["passed"] += 1
            else:
                component_counts[result.component]["failed"] += 1
        
        return {
            "total_checks": total,
            "passed": passed,
            "failed": failed,
            "success_rate": (passed / total * 100) if total > 0 else 0,
            "level_counts": level_counts,
            "component_counts": component_counts,
            "has_critical_issues": level_counts.get("critical", 0) > 0,
            "has_errors": level_counts.get("error", 0) > 0,
            "has_warnings": level_counts.get("warning", 0) > 0
        }


# Global validator instance
_validator: Optional[ConfigValidator] = None


def get_config_validator() -> ConfigValidator:
    """Get the global config validator instance."""
    global _validator
    if _validator is None:
        _validator = ConfigValidator()
    return _validator


def validate_startup_configuration() -> bool:
    """
    Validate configuration at startup.
    Returns True if system can start, False if critical issues found.
    
    This function implements graceful degradation by:
    - Allowing system to start with warnings and non-critical errors
    - Only blocking startup for truly critical issues
    - Logging degradation information for operational awareness
    """
    validator = get_config_validator()
    results = validator.validate_all()
    
    # Check for critical issues that prevent startup
    critical_issues = [r for r in results if r.level == ValidationLevel.CRITICAL and not r.status]
    
    # Check for errors that might affect functionality but allow graceful degradation
    error_issues = [r for r in results if r.level == ValidationLevel.ERROR and not r.status]
    warning_issues = [r for r in results if r.level == ValidationLevel.WARNING and not r.status]
    
    if critical_issues:
        logger.critical(f"Found {len(critical_issues)} critical configuration issues that prevent startup:")
        for issue in critical_issues:
            logger.critical(f"  - {issue.component}.{issue.check}: {issue.message}")
        return False
    
    # Log errors and warnings but allow startup (graceful degradation)
    if error_issues:
        logger.error(f"Found {len(error_issues)} configuration errors. System will attempt graceful degradation:")
        for issue in error_issues:
            logger.error(f"  - {issue.component}.{issue.check}: {issue.message}")
            if issue.details and issue.details.get("graceful_degradation"):
                logger.info(f"    Degradation: {issue.details['graceful_degradation']}")
    
    if warning_issues:
        logger.warning(f"Found {len(warning_issues)} configuration warnings:")
        for issue in warning_issues:
            logger.warning(f"  - {issue.component}.{issue.check}: {issue.message}")
    
    # Log degradation summary
    degradation_results = [r for r in results if r.component == "degradation"]
    if degradation_results:
        overall_degradation = next((r for r in degradation_results if r.check == "overall_capability"), None)
        if overall_degradation:
            if overall_degradation.status:
                logger.info(f"Graceful degradation status: {overall_degradation.message}")
            else:
                logger.warning(f"Graceful degradation concern: {overall_degradation.message}")
    
    # System can start even with errors/warnings due to graceful degradation
    logger.info("Configuration validation completed. System will start with graceful degradation for any missing components.")
    return True