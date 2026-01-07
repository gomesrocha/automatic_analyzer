"""Application settings and configuration management."""

import os
from typing import Any, Dict, List, Optional

from pydantic import Field, validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings with environment-specific profiles."""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )
    
    # Environment
    environment: str = Field(default="dev", description="Environment profile: dev, test, prod")
    
    # Database
    database_url: str = Field(
        default="sqlite:///./ado_analyzer.db",
        description="Database connection URL"
    )
    database_pool_size: int = Field(
        default=10,
        description="Database connection pool size"
    )
    database_max_overflow: int = Field(
        default=20,
        description="Database connection pool max overflow"
    )
    
    # Ollama (Legacy - will be replaced by Local LLM)
    ollama_base_url: str = Field(
        default="http://localhost:11434",
        description="Ollama API base URL"
    )
    ollama_model: str = Field(
        default="llama2",
        description="Ollama model name for analysis"
    )
    ollama_timeout_seconds: int = Field(
        default=300,
        description="Ollama request timeout in seconds"
    )
    
    # Local LLM Configuration
    llm_model_path: str = Field(
        default="./gguf/llama-3.2-1b-instruct-q4_k_m.gguf",
        description="Path to GGUF model file for local LLM"
    )
    llm_context_length: int = Field(
        default=4096,
        description="Context length for local LLM"
    )
    llm_threads: int = Field(
        default=4,
        description="Number of threads for local LLM inference"
    )
    llm_cache_enabled: bool = Field(
        default=True,
        description="Enable model caching in memory"
    )
    llm_temperature: float = Field(
        default=0.0,
        description="Temperature for local LLM generation (0.0 = deterministic)"
    )
    llm_max_tokens: int = Field(
        default=1000,
        description="Maximum tokens to generate"
    )
    llm_gpu_layers: int = Field(
        default=0,
        description="Number of layers to offload to GPU (0 = CPU only)"
    )
    llm_batch_size: int = Field(
        default=512,
        description="Batch size for LLM processing"
    )
    llm_memory_limit_gb: float = Field(
        default=4.0,
        description="Memory limit for LLM in GB"
    )
    llm_health_check_interval_seconds: int = Field(
        default=300,
        description="Interval for LLM health checks in seconds"
    )
    llm_preload_model: bool = Field(
        default=True,
        description="Preload model on startup"
    )
    
    # Sync configuration
    collect_interval_minutes: int = Field(
        default=1440,  # 24 hours
        description="Interval between automatic sync runs in minutes"
    )
    sync_batch_size: int = Field(
        default=200,
        description="Number of work items to process in each batch"
    )
    sync_max_concurrent: int = Field(
        default=3,
        description="Maximum concurrent sync operations"
    )
    
    # HTTP configuration
    http_timeout_seconds: int = Field(
        default=120,
        description="HTTP request timeout for external services"
    )
    allow_origins: List[str] = Field(
        default=["*"],
        description="CORS allowed origins"
    )
    
    # Retry configuration
    retry_max_attempts: int = Field(
        default=3,
        description="Maximum number of retry attempts for failed requests"
    )
    retry_backoff_base_ms: int = Field(
        default=1000,
        description="Base delay in milliseconds for exponential backoff"
    )
    retry_jitter_ms: int = Field(
        default=100,
        description="Jitter in milliseconds for retry delays"
    )
    
    # Security
    secret_key: str = Field(
        default="dev-secret-key-change-in-production",
        description="Secret key for encryption"
    )
    api_key: Optional[str] = Field(
        default=None,
        description="Optional API key for authentication"
    )
    
    # Rate limiting
    rate_limit_requests_per_minute: int = Field(
        default=100,
        description="Rate limit: requests per minute per client"
    )
    rate_limit_burst_requests: int = Field(
        default=20,
        description="Rate limit: burst requests per 10 seconds"
    )
    
    # Logging
    log_level: str = Field(
        default="INFO",
        description="Logging level"
    )
    log_format: str = Field(
        default="json",
        description="Log format: json or plain"
    )
    
    # Observability
    metrics_enabled: bool = Field(
        default=True,
        description="Enable Prometheus metrics collection"
    )
    metrics_port: int = Field(
        default=8001,
        description="Port for metrics server"
    )
    tracing_enabled: bool = Field(
        default=True,
        description="Enable distributed tracing"
    )
    tracing_endpoint: Optional[str] = Field(
        default=None,
        description="OTLP tracing endpoint"
    )
    
    # Feature flags
    enable_periodic_sync: bool = Field(
        default=True,
        description="Enable periodic background sync"
    )
    enable_analysis_caching: bool = Field(
        default=True,
        description="Enable analysis result caching"
    )
    enable_content_hash_optimization: bool = Field(
        default=True,
        description="Enable content hash optimization for analysis"
    )
    
    # Performance tuning
    max_request_size_mb: int = Field(
        default=10,
        description="Maximum request size in MB"
    )
    analysis_batch_size: int = Field(
        default=10,
        description="Number of stories to analyze in parallel"
    )
    
    # Report Configuration
    reports_output_dir: str = Field(
        default="./reports",
        description="Reports output directory"
    )
    reports_cache_ttl_hours: int = Field(
        default=24,
        description="Report cache TTL in hours"
    )
    reports_max_stories: int = Field(
        default=1000,
        description="Maximum stories per report"
    )
    reports_template_dir: str = Field(
        default="./templates/reports",
        description="Report templates directory"
    )
    reports_cleanup_days: int = Field(
        default=7,
        description="Days to keep reports before cleanup"
    )
    reports_max_concurrent_generation: int = Field(
        default=3,
        description="Maximum concurrent report generation tasks"
    )
    reports_default_format: str = Field(
        default="html",
        description="Default report format: html, json, pdf"
    )
    reports_enable_background_generation: bool = Field(
        default=True,
        description="Enable background report generation"
    )
    reports_background_task_timeout_minutes: int = Field(
        default=60,
        description="Timeout for background report generation in minutes"
    )
    reports_file_size_limit_mb: int = Field(
        default=100,
        description="Maximum report file size in MB"
    )
    reports_enable_compression: bool = Field(
        default=True,
        description="Enable report file compression"
    )
    
    # Evolution Configuration
    evolution_comparison_days: int = Field(
        default=30,
        description="Days for evolution comparison"
    )
    evolution_significant_change: float = Field(
        default=1.0,
        description="Threshold for significant change"
    )
    evolution_max_versions_per_story: int = Field(
        default=50,
        description="Maximum number of analysis versions to keep per story"
    )
    evolution_trend_analysis_window_days: int = Field(
        default=90,
        description="Window in days for trend analysis"
    )
    evolution_enable_automatic_cleanup: bool = Field(
        default=True,
        description="Enable automatic cleanup of old analysis versions"
    )
    evolution_cleanup_interval_hours: int = Field(
        default=24,
        description="Interval for evolution data cleanup in hours"
    )
    evolution_regression_threshold: float = Field(
        default=-1.0,
        description="Score delta threshold to consider as regression"
    )
    evolution_improvement_threshold: float = Field(
        default=1.0,
        description="Score delta threshold to consider as improvement"
    )
    
    # Background Tasks Configuration
    background_tasks_max_concurrent: int = Field(
        default=5,
        description="Maximum concurrent background tasks"
    )
    background_tasks_cleanup_interval_hours: int = Field(
        default=6,
        description="Interval for background task cleanup in hours"
    )
    background_tasks_max_age_hours: int = Field(
        default=72,
        description="Maximum age for completed background tasks in hours"
    )
    background_tasks_retry_attempts: int = Field(
        default=3,
        description="Number of retry attempts for failed background tasks"
    )
    background_tasks_retry_delay_seconds: int = Field(
        default=60,
        description="Delay between retry attempts in seconds"
    )
    
    # Cache Configuration
    cache_enabled: bool = Field(
        default=True,
        description="Enable caching system"
    )
    cache_type: str = Field(
        default="memory",
        description="Cache type: memory, redis, database"
    )
    cache_redis_url: Optional[str] = Field(
        default=None,
        description="Redis URL for cache (if using Redis)"
    )
    cache_default_ttl_seconds: int = Field(
        default=3600,
        description="Default cache TTL in seconds"
    )
    cache_max_size_mb: int = Field(
        default=256,
        description="Maximum cache size in MB"
    )
    
    # API Configuration
    api_version: str = Field(
        default="v2",
        description="API version"
    )
    api_enable_swagger: bool = Field(
        default=True,
        description="Enable Swagger/OpenAPI documentation"
    )
    api_enable_redoc: bool = Field(
        default=True,
        description="Enable ReDoc documentation"
    )
    api_request_timeout_seconds: int = Field(
        default=300,
        description="API request timeout in seconds"
    )
    api_max_page_size: int = Field(
        default=1000,
        description="Maximum page size for paginated endpoints"
    )
    api_default_page_size: int = Field(
        default=50,
        description="Default page size for paginated endpoints"
    )
    
    # Migration Configuration
    migration_auto_run: bool = Field(
        default=True,
        description="Automatically run migrations on startup"
    )
    migration_backup_enabled: bool = Field(
        default=True,
        description="Create backup before running migrations"
    )
    migration_backup_dir: str = Field(
        default="./backups",
        description="Directory for migration backups"
    )
    migration_timeout_seconds: int = Field(
        default=600,
        description="Timeout for migration operations in seconds"
    )
    
    # Monitoring Configuration
    monitoring_health_check_interval_seconds: int = Field(
        default=30,
        description="Health check interval in seconds"
    )
    monitoring_metrics_collection_interval_seconds: int = Field(
        default=15,
        description="Metrics collection interval in seconds"
    )
    monitoring_alert_thresholds: Dict[str, float] = Field(
        default_factory=lambda: {
            "cpu_usage_percent": 80.0,
            "memory_usage_percent": 85.0,
            "disk_usage_percent": 90.0,
            "error_rate_percent": 5.0,
            "response_time_ms": 5000.0
        },
        description="Alert thresholds for monitoring"
    )
    monitoring_enable_detailed_logging: bool = Field(
        default=False,
        description="Enable detailed monitoring logging"
    )
    
    @validator('environment')
    def validate_environment(cls, v):
        """Validate environment value."""
        valid_environments = ['dev', 'test', 'prod']
        if v not in valid_environments:
            raise ValueError(f'Environment must be one of: {valid_environments}')
        return v
    
    @validator('log_level')
    def validate_log_level(cls, v):
        """Validate log level."""
        valid_levels = ['DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL']
        if v.upper() not in valid_levels:
            raise ValueError(f'Log level must be one of: {valid_levels}')
        return v.upper()
    
    @validator('log_format')
    def validate_log_format(cls, v):
        """Validate log format."""
        valid_formats = ['json', 'plain']
        if v not in valid_formats:
            raise ValueError(f'Log format must be one of: {valid_formats}')
        return v
    
    @validator('allow_origins')
    def validate_cors_origins(cls, v):
        """Validate CORS origins."""
        if not v:
            return ["*"]  # Default to allow all in development
        return v
    
    @validator('secret_key')
    def validate_secret_key(cls, v, values):
        """Validate secret key."""
        environment = values.get('environment', 'dev')
        if environment == 'prod' and len(v) < 32:
            raise ValueError('Secret key must be at least 32 characters in production')
        return v
    
    @validator('reports_default_format')
    def validate_reports_default_format(cls, v):
        """Validate reports default format."""
        valid_formats = ['html', 'json', 'pdf']
        if v not in valid_formats:
            raise ValueError(f'Reports default format must be one of: {valid_formats}')
        return v
    
    @validator('cache_type')
    def validate_cache_type(cls, v):
        """Validate cache type."""
        valid_types = ['memory', 'redis', 'database']
        if v not in valid_types:
            raise ValueError(f'Cache type must be one of: {valid_types}')
        return v
    
    @validator('api_version')
    def validate_api_version(cls, v):
        """Validate API version."""
        if not v.startswith('v'):
            raise ValueError('API version must start with "v" (e.g., v1, v2)')
        return v
    
    @validator('llm_model_path')
    def validate_llm_model_path(cls, v):
        """Validate LLM model path."""
        if not v.endswith('.gguf'):
            raise ValueError('LLM model path must point to a .gguf file')
        return v
    
    @property
    def is_development(self) -> bool:
        """Check if running in development environment."""
        return self.environment == "dev"
    
    @property
    def is_production(self) -> bool:
        """Check if running in production environment."""
        return self.environment == "prod"
    
    @property
    def is_testing(self) -> bool:
        """Check if running in test environment."""
        return self.environment == "test"
    
    def get_database_config(self) -> Dict[str, Any]:
        """Get database configuration."""
        config = {
            "url": self.database_url,
            "echo": self.is_development,
        }
        
        if not self.database_url.startswith("sqlite"):
            config.update({
                "pool_size": self.database_pool_size,
                "max_overflow": self.database_max_overflow,
                "pool_pre_ping": True,
                "pool_recycle": 3600,
            })
        
        return config
    
    def get_cors_config(self) -> Dict[str, Any]:
        """Get CORS configuration."""
        if self.is_development and "*" in self.allow_origins:
            return {
                "allow_origins": ["*"],
                "allow_credentials": False,
            }
        else:
            return {
                "allow_origins": self.allow_origins,
                "allow_credentials": True,
            }
    
    def get_rate_limit_config(self) -> Dict[str, Any]:
        """Get rate limiting configuration."""
        return {
            "enabled": not self.is_development,
            "requests_per_minute": self.rate_limit_requests_per_minute,
            "burst_requests": self.rate_limit_burst_requests,
        }
    
    def get_feature_flags(self) -> Dict[str, bool]:
        """Get all feature flags."""
        return {
            "periodic_sync": self.enable_periodic_sync,
            "analysis_caching": self.enable_analysis_caching,
            "content_hash_optimization": self.enable_content_hash_optimization,
            "metrics": self.metrics_enabled,
            "tracing": self.tracing_enabled,
            "background_reports": self.reports_enable_background_generation,
            "evolution_tracking": True,  # Always enabled in V2
            "local_llm": True,  # Always enabled in V2
            "cache": self.cache_enabled,
        }
    
    def get_llm_config(self) -> Dict[str, Any]:
        """Get Local LLM configuration."""
        return {
            "model_path": self.llm_model_path,
            "context_length": self.llm_context_length,
            "threads": self.llm_threads,
            "cache_enabled": self.llm_cache_enabled,
            "temperature": self.llm_temperature,
            "max_tokens": self.llm_max_tokens,
            "gpu_layers": self.llm_gpu_layers,
            "batch_size": self.llm_batch_size,
            "memory_limit_gb": self.llm_memory_limit_gb,
            "preload_model": self.llm_preload_model,
            "health_check_interval": self.llm_health_check_interval_seconds,
        }
    
    def get_reports_config(self) -> Dict[str, Any]:
        """Get reports configuration."""
        return {
            "output_dir": self.reports_output_dir,
            "template_dir": self.reports_template_dir,
            "cache_ttl_hours": self.reports_cache_ttl_hours,
            "max_stories": self.reports_max_stories,
            "cleanup_days": self.reports_cleanup_days,
            "max_concurrent_generation": self.reports_max_concurrent_generation,
            "default_format": self.reports_default_format,
            "enable_background_generation": self.reports_enable_background_generation,
            "background_task_timeout_minutes": self.reports_background_task_timeout_minutes,
            "file_size_limit_mb": self.reports_file_size_limit_mb,
            "enable_compression": self.reports_enable_compression,
        }
    
    def get_evolution_config(self) -> Dict[str, Any]:
        """Get evolution tracking configuration."""
        return {
            "comparison_days": self.evolution_comparison_days,
            "significant_change": self.evolution_significant_change,
            "max_versions_per_story": self.evolution_max_versions_per_story,
            "trend_analysis_window_days": self.evolution_trend_analysis_window_days,
            "enable_automatic_cleanup": self.evolution_enable_automatic_cleanup,
            "cleanup_interval_hours": self.evolution_cleanup_interval_hours,
            "regression_threshold": self.evolution_regression_threshold,
            "improvement_threshold": self.evolution_improvement_threshold,
        }
    
    def get_background_tasks_config(self) -> Dict[str, Any]:
        """Get background tasks configuration."""
        return {
            "max_concurrent": self.background_tasks_max_concurrent,
            "cleanup_interval_hours": self.background_tasks_cleanup_interval_hours,
            "max_age_hours": self.background_tasks_max_age_hours,
            "retry_attempts": self.background_tasks_retry_attempts,
            "retry_delay_seconds": self.background_tasks_retry_delay_seconds,
        }
    
    def get_cache_config(self) -> Dict[str, Any]:
        """Get cache configuration."""
        return {
            "enabled": self.cache_enabled,
            "type": self.cache_type,
            "redis_url": self.cache_redis_url,
            "default_ttl_seconds": self.cache_default_ttl_seconds,
            "max_size_mb": self.cache_max_size_mb,
        }
    
    def get_api_config(self) -> Dict[str, Any]:
        """Get API configuration."""
        return {
            "version": self.api_version,
            "enable_swagger": self.api_enable_swagger and self.is_development,
            "enable_redoc": self.api_enable_redoc and self.is_development,
            "request_timeout_seconds": self.api_request_timeout_seconds,
            "max_page_size": self.api_max_page_size,
            "default_page_size": self.api_default_page_size,
        }
    
    def get_migration_config(self) -> Dict[str, Any]:
        """Get migration configuration."""
        return {
            "auto_run": self.migration_auto_run,
            "backup_enabled": self.migration_backup_enabled,
            "backup_dir": self.migration_backup_dir,
            "timeout_seconds": self.migration_timeout_seconds,
        }
    
    def get_monitoring_config(self) -> Dict[str, Any]:
        """Get monitoring configuration."""
        return {
            "health_check_interval_seconds": self.monitoring_health_check_interval_seconds,
            "metrics_collection_interval_seconds": self.monitoring_metrics_collection_interval_seconds,
            "alert_thresholds": self.monitoring_alert_thresholds,
            "enable_detailed_logging": self.monitoring_enable_detailed_logging,
        }
    
    def validate_configuration(self) -> List[str]:
        """Validate configuration and return list of warnings/errors."""
        warnings = []
        
        # Production-specific validations
        if self.is_production:
            if self.secret_key == "dev-secret-key-change-in-production":
                warnings.append("Using default secret key in production")
            
            if "*" in self.allow_origins:
                warnings.append("CORS allows all origins in production")
            
            if not self.database_url.startswith("postgresql"):
                warnings.append("Using non-PostgreSQL database in production")
            
            if self.cache_type == "memory":
                warnings.append("Using memory cache in production, consider Redis")
            
            if self.api_enable_swagger or self.api_enable_redoc:
                warnings.append("API documentation enabled in production")
        
        # General validations
        if self.sync_batch_size > 1000:
            warnings.append("Sync batch size is very large, may cause performance issues")
        
        if self.http_timeout_seconds < 30:
            warnings.append("HTTP timeout is very low, may cause frequent timeouts")
        
        # LLM validations
        if self.llm_threads > 16:
            warnings.append("LLM thread count is very high, may cause resource contention")
        
        if self.llm_memory_limit_gb > 16:
            warnings.append("LLM memory limit is very high, ensure sufficient system memory")
        
        # Report validations
        if self.reports_max_stories > 5000:
            warnings.append("Maximum stories per report is very high, may cause performance issues")
        
        if self.reports_file_size_limit_mb > 500:
            warnings.append("Report file size limit is very high")
        
        # Background task validations
        if self.background_tasks_max_concurrent > 10:
            warnings.append("Maximum concurrent background tasks is very high")
        
        # Evolution validations
        if self.evolution_max_versions_per_story > 100:
            warnings.append("Maximum versions per story is very high, may impact database performance")
        
        # Cache validations
        if self.cache_enabled and self.cache_type == "redis" and not self.cache_redis_url:
            warnings.append("Redis cache enabled but no Redis URL provided")
        
        if self.cache_max_size_mb > 1024:
            warnings.append("Cache size limit is very high, ensure sufficient memory")
        
        return warnings


class EnvironmentConfig:
    """Environment-specific configuration loader."""
    
    @staticmethod
    def load_from_file(file_path: str) -> Dict[str, str]:
        """Load configuration from file."""
        config = {}
        
        if os.path.exists(file_path):
            with open(file_path, 'r') as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key, value = line.split('=', 1)
                        config[key.strip()] = value.strip().strip('"\'')
        
        return config
    
    @staticmethod
    def get_environment_profile() -> str:
        """Get environment profile from various sources."""
        # Check environment variable
        env = os.getenv('ENVIRONMENT', os.getenv('ENV', 'dev'))
        
        # Check for common deployment indicators
        if os.getenv('KUBERNETES_SERVICE_HOST'):
            return 'prod'
        elif os.getenv('CI'):
            return 'test'
        
        return env.lower()


# Global settings instance
settings = Settings()

# Validate configuration on startup
config_warnings = settings.validate_configuration()
if config_warnings:
    import logging
    logger = logging.getLogger(__name__)
    for warning in config_warnings:
        logger.warning(f"Configuration warning: {warning}")    
   
 # INVEST Configuration
    invest_validation_enabled: bool = Field(
        default=True,
        description="Enable INVEST criteria validation in analysis"
    )
    invest_weights_independent: float = Field(
        default=0.15,
        description="Weight for Independent criterion in INVEST scoring"
    )
    invest_weights_negotiable: float = Field(
        default=0.10,
        description="Weight for Negotiable criterion in INVEST scoring"
    )
    invest_weights_valuable: float = Field(
        default=0.20,
        description="Weight for Valuable criterion in INVEST scoring"
    )
    invest_weights_estimable: float = Field(
        default=0.15,
        description="Weight for Estimable criterion in INVEST scoring"
    )
    invest_weights_small: float = Field(
        default=0.15,
        description="Weight for Small criterion in INVEST scoring"
    )
    invest_weights_testable: float = Field(
        default=0.25,
        description="Weight for Testable criterion in INVEST scoring (highest)"
    )
    invest_max_score_without_criteria: int = Field(
        default=2,
        description="Maximum score for stories without acceptance criteria"
    )
    invest_acceptance_criteria_min_length: int = Field(
        default=10,
        description="Minimum length for meaningful acceptance criteria"
    )
    invest_penalty_multiple_low_scores_threshold: int = Field(
        default=3,
        description="Number of low INVEST scores that trigger penalty"
    )
    invest_penalty_large_story_title_length: int = Field(
        default=100,
        description="Title length that triggers large story penalty"
    )
    invest_analysis_timeout_seconds: int = Field(
        default=60,
        description="Timeout for INVEST analysis generation"
    )
    invest_fallback_enabled: bool = Field(
        default=True,
        description="Enable fallback scoring when INVEST analysis fails"
    )
    
    # Incremental Sync Configuration
    incremental_sync_enabled: bool = Field(
        default=True,
        description="Enable incremental synchronization"
    )
    incremental_sync_frequency_minutes: int = Field(
        default=15,
        description="Frequency of incremental sync in minutes"
    )
    incremental_sync_batch_size: int = Field(
        default=100,
        description="Batch size for incremental sync processing"
    )
    incremental_sync_max_retries: int = Field(
        default=3,
        description="Maximum retries for failed sync operations"
    )
    incremental_sync_retry_delay_seconds: int = Field(
        default=5,
        description="Delay between sync retries in seconds"
    )
    incremental_sync_change_detection_sensitivity: float = Field(
        default=0.8,
        description="Sensitivity for change detection (0.0=all changes, 1.0=major only)"
    )
    incremental_sync_history_retention_days: int = Field(
        default=30,
        description="Number of days to retain sync history"
    )
    incremental_sync_max_items_per_sync: int = Field(
        default=1000,
        description="Maximum items to process in single sync operation"
    )
    incremental_sync_parallel_processing: bool = Field(
        default=True,
        description="Enable parallel processing for sync operations"
    )
    incremental_sync_auto_fallback_to_full: bool = Field(
        default=True,
        description="Automatically fallback to full sync when incremental fails"
    )
    
    @validator("invest_weights_independent", "invest_weights_negotiable", "invest_weights_valuable", 
              "invest_weights_estimable", "invest_weights_small", "invest_weights_testable")
    def validate_invest_weights(cls, v):
        """Validate INVEST weights are between 0 and 1."""
        if not 0 <= v <= 1:
            raise ValueError("INVEST weights must be between 0 and 1")
        return v
    
    @validator("invest_max_score_without_criteria")
    def validate_max_score_without_criteria(cls, v):
        """Validate max score without criteria is reasonable."""
        if not 1 <= v <= 3:
            raise ValueError("Max score without criteria must be between 1 and 3")
        return v
    
    @validator("incremental_sync_change_detection_sensitivity")
    def validate_change_detection_sensitivity(cls, v):
        """Validate change detection sensitivity is between 0 and 1."""
        if not 0 <= v <= 1:
            raise ValueError("Change detection sensitivity must be between 0 and 1")
        return v
    
    def get_invest_config(self) -> Dict[str, Any]:
        """Get INVEST configuration."""
        return {
            "validation_enabled": self.invest_validation_enabled,
            "weights": {
                "independent": self.invest_weights_independent,
                "negotiable": self.invest_weights_negotiable,
                "valuable": self.invest_weights_valuable,
                "estimable": self.invest_weights_estimable,
                "small": self.invest_weights_small,
                "testable": self.invest_weights_testable
            },
            "max_score_without_criteria": self.invest_max_score_without_criteria,
            "acceptance_criteria_min_length": self.invest_acceptance_criteria_min_length,
            "penalty_multiple_low_scores_threshold": self.invest_penalty_multiple_low_scores_threshold,
            "penalty_large_story_title_length": self.invest_penalty_large_story_title_length,
            "analysis_timeout_seconds": self.invest_analysis_timeout_seconds,
            "fallback_enabled": self.invest_fallback_enabled
        }
    
    def get_incremental_sync_config(self) -> Dict[str, Any]:
        """Get incremental sync configuration."""
        return {
            "enabled": self.incremental_sync_enabled,
            "frequency_minutes": self.incremental_sync_frequency_minutes,
            "batch_size": self.incremental_sync_batch_size,
            "max_retries": self.incremental_sync_max_retries,
            "retry_delay_seconds": self.incremental_sync_retry_delay_seconds,
            "change_detection_sensitivity": self.incremental_sync_change_detection_sensitivity,
            "history_retention_days": self.incremental_sync_history_retention_days,
            "max_items_per_sync": self.incremental_sync_max_items_per_sync,
            "parallel_processing": self.incremental_sync_parallel_processing,
            "auto_fallback_to_full": self.incremental_sync_auto_fallback_to_full
        }n 0 and 1")
        return v
    
    def get_invest_weights(self) -> Dict[str, float]:
        """Get INVEST weights as dictionary."""
        return {
            'independent': self.invest_weights_independent,
            'negotiable': self.invest_weights_negotiable,
            'valuable': self.invest_weights_valuable,
            'estimable': self.invest_weights_estimable,
            'small': self.invest_weights_small,
            'testable': self.invest_weights_testable
        }
    
    def validate_invest_weights_sum(self) -> bool:
        """Validate that INVEST weights sum to approximately 1.0."""
        weights = self.get_invest_weights()
        total = sum(weights.values())
        return abs(total - 1.0) < 0.01  # Allow small floating point differences
    
    def get_incremental_sync_config(self) -> Dict[str, Any]:
        """Get incremental sync configuration as dictionary."""
        return {
            'enabled': self.incremental_sync_enabled,
            'frequency_minutes': self.incremental_sync_frequency_minutes,
            'batch_size': self.incremental_sync_batch_size,
            'max_retries': self.incremental_sync_max_retries,
            'retry_delay_seconds': self.incremental_sync_retry_delay_seconds,
            'change_detection_sensitivity': self.incremental_sync_change_detection_sensitivity,
            'history_retention_days': self.incremental_sync_history_retention_days,
            'max_items_per_sync': self.incremental_sync_max_items_per_sync,
            'parallel_processing': self.incremental_sync_parallel_processing,
            'auto_fallback_to_full': self.incremental_sync_auto_fallback_to_full
        }
    
    def get_invest_config(self) -> Dict[str, Any]:
        """Get INVEST configuration as dictionary."""
        return {
            'validation_enabled': self.invest_validation_enabled,
            'weights': self.get_invest_weights(),
            'max_score_without_criteria': self.invest_max_score_without_criteria,
            'acceptance_criteria_min_length': self.invest_acceptance_criteria_min_length,
            'penalty_thresholds': {
                'multiple_low_scores': self.invest_penalty_multiple_low_scores_threshold,
                'large_story_title_length': self.invest_penalty_large_story_title_length
            },
            'analysis_timeout_seconds': self.invest_analysis_timeout_seconds,
            'fallback_enabled': self.invest_fallback_enabled
        }