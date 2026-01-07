"""Prometheus metrics collection and instrumentation."""

import time
from contextlib import contextmanager
from typing import Dict, List, Optional

from prometheus_client import Counter, Gauge, Histogram, Info, start_http_server

# Application info
app_info = Info('ado_sync_analyzer_info', 'Application information')
app_info.info({
    'version': '1.0.0',
    'environment': 'development'  # This would be set from settings
})

# Sync metrics
sync_requests_total = Counter(
    'sync_requests_total',
    'Total number of sync requests',
    ['client', 'project', 'status']
)

sync_batch_seconds = Histogram(
    'sync_batch_seconds',
    'Time spent processing sync batches',
    ['client', 'project'],
    buckets=[0.1, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0]
)

stories_processed_total = Counter(
    'stories_processed_total',
    'Total number of stories processed',
    ['client', 'project', 'operation']  # operation: created, updated, skipped
)

# ADO client metrics
ado_http_requests_total = Counter(
    'ado_http_requests_total',
    'Total number of ADO HTTP requests',
    ['status', 'operation', 'organization']  # operation: get_projects, query_work_items, get_work_items_batch
)

ado_request_duration_seconds = Histogram(
    'ado_request_duration_seconds',
    'Duration of ADO HTTP requests',
    ['operation', 'organization'],
    buckets=[0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0, 60.0]
)

ado_rate_limit_hits_total = Counter(
    'ado_rate_limit_hits_total',
    'Total number of ADO rate limit hits',
    ['organization']
)

# Analysis metrics
analysis_requests_total = Counter(
    'analysis_requests_total',
    'Total number of analysis requests',
    ['model', 'status']  # status: success, failed, timeout
)

analysis_duration_seconds = Histogram(
    'analysis_duration_seconds',
    'Duration of analysis requests',
    ['model'],
    buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0]
)

stories_analyzed_total = Counter(
    'stories_analyzed_total',
    'Total number of stories analyzed',
    ['reason', 'model']  # reason: created, content_changed, reanalysis
)

analysis_scores_histogram = Histogram(
    'analysis_scores',
    'Distribution of analysis overall scores',
    ['model'],
    buckets=[1, 2, 3, 4, 5]
)

# LLM-specific metrics
llm_model_loading_duration_seconds = Histogram(
    'llm_model_loading_duration_seconds',
    'Time taken to load LLM model',
    ['model_path', 'status'],  # status: success, failed
    buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0]
)

llm_model_memory_usage_bytes = Gauge(
    'llm_model_memory_usage_bytes',
    'Memory usage of loaded LLM model in bytes',
    ['model_path']
)

llm_inference_duration_seconds = Histogram(
    'llm_inference_duration_seconds',
    'Duration of LLM inference requests',
    ['model_path', 'context_length_bucket'],  # context_length_bucket: small, medium, large
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0, 120.0]
)

llm_inference_tokens_total = Counter(
    'llm_inference_tokens_total',
    'Total number of tokens processed by LLM',
    ['model_path', 'token_type']  # token_type: input, output
)

llm_inference_requests_total = Counter(
    'llm_inference_requests_total',
    'Total number of LLM inference requests',
    ['model_path', 'status']  # status: success, failed, timeout
)

llm_model_health_status = Gauge(
    'llm_model_health_status',
    'Health status of LLM model (1=healthy, 0=unhealthy)',
    ['model_path']
)

llm_context_length_usage = Histogram(
    'llm_context_length_usage',
    'Distribution of context length usage',
    ['model_path'],
    buckets=[100, 500, 1000, 2000, 4000, 8000, 16000, 32000]
)

llm_generation_temperature = Histogram(
    'llm_generation_temperature',
    'Distribution of generation temperature values',
    ['model_path'],
    buckets=[0.0, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0, 1.5, 2.0]
)

llm_concurrent_requests = Gauge(
    'llm_concurrent_requests',
    'Number of concurrent LLM requests being processed',
    ['model_path']
)

llm_queue_size = Gauge(
    'llm_queue_size',
    'Number of requests waiting in LLM queue',
    ['model_path']
)

llm_errors_total = Counter(
    'llm_errors_total',
    'Total number of LLM errors',
    ['model_path', 'error_type']  # error_type: oom, timeout, model_error, validation_error
)

# Report generation metrics
report_generation_requests_total = Counter(
    'report_generation_requests_total',
    'Total number of report generation requests',
    ['project_id', 'report_type', 'status']  # status: success, failed, timeout
)

report_generation_duration_seconds = Histogram(
    'report_generation_duration_seconds',
    'Duration of report generation requests',
    ['project_id', 'report_type'],
    buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0, 600.0, 1200.0]
)

report_file_size_bytes = Histogram(
    'report_file_size_bytes',
    'Size of generated report files in bytes',
    ['report_type'],
    buckets=[1024, 10240, 102400, 1048576, 10485760, 104857600]  # 1KB to 100MB
)

report_stories_included = Histogram(
    'report_stories_included',
    'Number of stories included in reports',
    ['project_id', 'report_type'],
    buckets=[1, 10, 50, 100, 500, 1000, 5000, 10000]
)

report_cache_hits_total = Counter(
    'report_cache_hits_total',
    'Total number of report cache hits',
    ['project_id', 'report_type']
)

report_cache_misses_total = Counter(
    'report_cache_misses_total',
    'Total number of report cache misses',
    ['project_id', 'report_type']
)

report_template_rendering_duration_seconds = Histogram(
    'report_template_rendering_duration_seconds',
    'Duration of report template rendering',
    ['template_name'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 30.0]
)

report_data_aggregation_duration_seconds = Histogram(
    'report_data_aggregation_duration_seconds',
    'Duration of report data aggregation',
    ['project_id'],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
)

report_active_generations = Gauge(
    'report_active_generations',
    'Number of active report generations',
    ['report_type']
)

report_queue_size = Gauge(
    'report_queue_size',
    'Number of reports waiting in generation queue'
)

report_complexity_score = Histogram(
    'report_complexity_score',
    'Complexity score of generated reports',
    ['project_id', 'report_type'],
    buckets=[1, 5, 10, 25, 50, 100, 250, 500]
)

report_user_downloads_total = Counter(
    'report_user_downloads_total',
    'Total number of report downloads by users',
    ['project_id', 'report_type', 'user_agent']
)

report_expiration_cleanups_total = Counter(
    'report_expiration_cleanups_total',
    'Total number of expired reports cleaned up',
    ['report_type']
)

report_storage_usage_bytes = Gauge(
    'report_storage_usage_bytes',
    'Total storage usage by reports in bytes'
)

report_errors_total = Counter(
    'report_errors_total',
    'Total number of report generation errors',
    ['project_id', 'report_type', 'error_type']  # error_type: template_error, data_error, file_error
)

# Quality evolution monitoring metrics
quality_score_changes_total = Counter(
    'quality_score_changes_total',
    'Total number of quality score changes',
    ['project_id', 'story_id', 'change_type']  # change_type: improvement, regression, no_change
)

quality_improvement_rate = Gauge(
    'quality_improvement_rate',
    'Rate of quality improvements over time',
    ['project_id', 'time_window']  # time_window: daily, weekly, monthly
)

quality_regression_rate = Gauge(
    'quality_regression_rate',
    'Rate of quality regressions over time',
    ['project_id', 'time_window']  # time_window: daily, weekly, monthly
)

quality_score_distribution = Histogram(
    'quality_score_distribution',
    'Distribution of current quality scores',
    ['project_id'],
    buckets=[1, 2, 3, 4, 5]
)

quality_score_delta_distribution = Histogram(
    'quality_score_delta_distribution',
    'Distribution of quality score changes',
    ['project_id', 'change_direction'],  # change_direction: positive, negative
    buckets=[-4, -3, -2, -1, 0, 1, 2, 3, 4]
)

analysis_frequency_per_story = Histogram(
    'analysis_frequency_per_story',
    'Frequency of analysis per story',
    ['project_id'],
    buckets=[1, 2, 3, 5, 10, 20, 50, 100]
)

quality_trend_slope = Gauge(
    'quality_trend_slope',
    'Slope of quality trend over time (positive=improving, negative=declining)',
    ['project_id', 'feature_id']
)

stories_analyzed_recently_total = Gauge(
    'stories_analyzed_recently_total',
    'Number of stories analyzed in recent time windows',
    ['project_id', 'time_window']  # time_window: 1h, 24h, 7d, 30d
)

quality_alerts_triggered_total = Counter(
    'quality_alerts_triggered_total',
    'Total number of quality alerts triggered',
    ['project_id', 'alert_type']  # alert_type: significant_regression, mass_improvement, stagnation
)

# NFR Generation metrics
nfr_generation_requests_total = Counter(
    'nfr_generation_requests_total',
    'Total number of NFR generation requests',
    ['story_id', 'status']  # status: success, failure, fallback
)

nfr_generation_duration_seconds = Histogram(
    'nfr_generation_duration_seconds',
    'Duration of NFR generation',
    ['story_id'],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
)

nfr_generated_count = Histogram(
    'nfr_generated_count',
    'Number of NFRs generated per story',
    ['story_id'],
    buckets=[1, 3, 5, 10, 15, 20, 30]
)

nfr_categories_distribution = Counter(
    'nfr_categories_distribution',
    'Distribution of NFR categories generated',
    ['category']  # category: Performance, Security, Usability, etc.
)

# Test Case Generation metrics
test_case_generation_requests_total = Counter(
    'test_case_generation_requests_total',
    'Total number of test case generation requests',
    ['story_id', 'status']  # status: success, failure, fallback
)

test_case_generation_duration_seconds = Histogram(
    'test_case_generation_duration_seconds',
    'Duration of test case generation',
    ['story_id'],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
)

test_cases_generated_count = Histogram(
    'test_cases_generated_count',
    'Number of test cases generated per story',
    ['story_id'],
    buckets=[1, 3, 5, 10, 15, 20, 30]
)

test_case_types_distribution = Counter(
    'test_case_types_distribution',
    'Distribution of test case types generated',
    ['test_type']  # test_type: Positive, Negative, Edge
)

average_time_between_analyses_seconds = Histogram(
    'average_time_between_analyses_seconds',
    'Average time between analyses for stories',
    ['project_id'],
    buckets=[3600, 86400, 604800, 2592000, 7776000]  # 1h, 1d, 1w, 1m, 3m
)

quality_volatility_score = Gauge(
    'quality_volatility_score',
    'Volatility score indicating how much quality scores fluctuate',
    ['project_id', 'story_id']
)

most_improved_stories_count = Gauge(
    'most_improved_stories_count',
    'Count of stories with significant improvements',
    ['project_id', 'improvement_threshold']  # improvement_threshold: 1, 2, 3
)

most_regressed_stories_count = Gauge(
    'most_regressed_stories_count',
    'Count of stories with significant regressions',
    ['project_id', 'regression_threshold']  # regression_threshold: 1, 2, 3
)

quality_consistency_score = Gauge(
    'quality_consistency_score',
    'Score indicating consistency of quality across features',
    ['project_id']
)

reanalysis_trigger_reasons_total = Counter(
    'reanalysis_trigger_reasons_total',
    'Total count of reanalysis triggers by reason',
    ['project_id', 'trigger_reason']  # trigger_reason: content_change, manual, scheduled, quality_alert
)

# System metrics
active_clients_total = Gauge(
    'active_clients_total',
    'Number of active clients'
)

database_connections_active = Gauge(
    'database_connections_active',
    'Number of active database connections'
)

# Error metrics
failures_total = Counter(
    'failures_total',
    'Total number of failures',
    ['component', 'kind', 'client']  # component: ado, ollama, database; kind: timeout, auth, network, etc.
)

# Circuit breaker metrics
circuit_breaker_state = Gauge(
    'circuit_breaker_state',
    'Circuit breaker state (0=closed, 1=open, 2=half_open)',
    ['service']
)

circuit_breaker_failures_total = Counter(
    'circuit_breaker_failures_total',
    'Total circuit breaker failures',
    ['service']
)

# Background task metrics
background_tasks_active = Gauge(
    'background_tasks_active',
    'Number of active background tasks',
    ['task_type']
)

background_tasks_completed_total = Counter(
    'background_tasks_completed_total',
    'Total completed background tasks',
    ['task_type', 'status']
)


class MetricsCollector:
    """Centralized metrics collection utilities."""
    
    @staticmethod
    def record_sync_request(client_name: str, project_name: str, status: str):
        """Record a sync request."""
        sync_requests_total.labels(
            client=client_name,
            project=project_name,
            status=status
        ).inc()
    
    @staticmethod
    @contextmanager
    def time_sync_batch(client_name: str, project_name: str):
        """Time a sync batch operation."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            sync_batch_seconds.labels(
                client=client_name,
                project=project_name
            ).observe(duration)
    
    @staticmethod
    def record_story_processed(client_name: str, project_name: str, operation: str):
        """Record a processed story."""
        stories_processed_total.labels(
            client=client_name,
            project=project_name,
            operation=operation
        ).inc()
    
    @staticmethod
    def record_ado_request(status: str, operation: str, organization: str):
        """Record an ADO HTTP request."""
        ado_http_requests_total.labels(
            status=status,
            operation=operation,
            organization=organization
        ).inc()
    
    @staticmethod
    @contextmanager
    def time_ado_request(operation: str, organization: str):
        """Time an ADO HTTP request."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            ado_request_duration_seconds.labels(
                operation=operation,
                organization=organization
            ).observe(duration)
    
    @staticmethod
    def record_ado_rate_limit(organization: str):
        """Record an ADO rate limit hit."""
        ado_rate_limit_hits_total.labels(organization=organization).inc()
    
    @staticmethod
    def record_analysis_request(model: str, status: str):
        """Record an analysis request."""
        analysis_requests_total.labels(model=model, status=status).inc()
    
    @staticmethod
    @contextmanager
    def time_analysis_request(model: str):
        """Time an analysis request."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            analysis_duration_seconds.labels(model=model).observe(duration)
    
    @staticmethod
    def record_story_analyzed(reason: str, model: str):
        """Record a story analysis."""
        stories_analyzed_total.labels(reason=reason, model=model).inc()
    
    @staticmethod
    def record_analysis_score(model: str, score: Optional[int]):
        """Record an analysis score."""
        if score is not None and 1 <= score <= 5:
            analysis_scores_histogram.labels(model=model).observe(score)
    
    @staticmethod
    def set_active_clients(count: int):
        """Set the number of active clients."""
        active_clients_total.set(count)
    
    @staticmethod
    def set_database_connections(count: int):
        """Set the number of active database connections."""
        database_connections_active.set(count)
    
    @staticmethod
    def record_failure(component: str, kind: str, client: str = "unknown"):
        """Record a failure."""
        failures_total.labels(
            component=component,
            kind=kind,
            client=client
        ).inc()
    
    @staticmethod
    def set_circuit_breaker_state(service: str, state: int):
        """Set circuit breaker state (0=closed, 1=open, 2=half_open)."""
        circuit_breaker_state.labels(service=service).set(state)
    
    @staticmethod
    def record_circuit_breaker_failure(service: str):
        """Record a circuit breaker failure."""
        circuit_breaker_failures_total.labels(service=service).inc()
    
    @staticmethod
    def increment_background_task(task_type: str):
        """Increment active background tasks."""
        background_tasks_active.labels(task_type=task_type).inc()
    
    @staticmethod
    def decrement_background_task(task_type: str):
        """Decrement active background tasks."""
        background_tasks_active.labels(task_type=task_type).dec()
    
    @staticmethod
    def record_background_task_completed(task_type: str, status: str):
        """Record a completed background task."""
        background_tasks_completed_total.labels(
            task_type=task_type,
            status=status
        ).inc()
    
    @staticmethod
    @contextmanager
    def track_background_task(task_type: str):
        """Context manager to track background task lifecycle."""
        MetricsCollector.increment_background_task(task_type)
        status = "success"
        try:
            yield
        except Exception:
            status = "failed"
            raise
        finally:
            MetricsCollector.decrement_background_task(task_type)
            MetricsCollector.record_background_task_completed(task_type, status)
    
    # LLM-specific metrics methods
    @staticmethod
    @contextmanager
    def time_llm_model_loading(model_path: str):
        """Time LLM model loading operation."""
        start_time = time.time()
        status = "success"
        try:
            yield
        except Exception:
            status = "failed"
            raise
        finally:
            duration = time.time() - start_time
            llm_model_loading_duration_seconds.labels(
                model_path=model_path,
                status=status
            ).observe(duration)
    
    @staticmethod
    def set_llm_model_memory_usage(model_path: str, memory_bytes: int):
        """Set LLM model memory usage."""
        llm_model_memory_usage_bytes.labels(model_path=model_path).set(memory_bytes)
    
    @staticmethod
    @contextmanager
    def time_llm_inference(model_path: str, context_length: int):
        """Time LLM inference operation."""
        # Categorize context length
        if context_length < 1000:
            context_bucket = "small"
        elif context_length < 4000:
            context_bucket = "medium"
        else:
            context_bucket = "large"
        
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            llm_inference_duration_seconds.labels(
                model_path=model_path,
                context_length_bucket=context_bucket
            ).observe(duration)
    
    @staticmethod
    def record_llm_tokens(model_path: str, input_tokens: int, output_tokens: int):
        """Record LLM token usage."""
        llm_inference_tokens_total.labels(
            model_path=model_path,
            token_type="input"
        ).inc(input_tokens)
        
        llm_inference_tokens_total.labels(
            model_path=model_path,
            token_type="output"
        ).inc(output_tokens)
    
    @staticmethod
    def record_llm_inference_request(model_path: str, status: str):
        """Record LLM inference request."""
        llm_inference_requests_total.labels(
            model_path=model_path,
            status=status
        ).inc()
    
    @staticmethod
    def set_llm_model_health(model_path: str, is_healthy: bool):
        """Set LLM model health status."""
        llm_model_health_status.labels(model_path=model_path).set(1 if is_healthy else 0)
    
    @staticmethod
    def record_llm_context_length(model_path: str, context_length: int):
        """Record LLM context length usage."""
        llm_context_length_usage.labels(model_path=model_path).observe(context_length)
    
    @staticmethod
    def record_llm_temperature(model_path: str, temperature: float):
        """Record LLM generation temperature."""
        llm_generation_temperature.labels(model_path=model_path).observe(temperature)
    
    @staticmethod
    def increment_llm_concurrent_requests(model_path: str):
        """Increment concurrent LLM requests."""
        llm_concurrent_requests.labels(model_path=model_path).inc()
    
    @staticmethod
    def decrement_llm_concurrent_requests(model_path: str):
        """Decrement concurrent LLM requests."""
        llm_concurrent_requests.labels(model_path=model_path).dec()
    
    @staticmethod
    def set_llm_queue_size(model_path: str, queue_size: int):
        """Set LLM queue size."""
        llm_queue_size.labels(model_path=model_path).set(queue_size)
    
    @staticmethod
    def record_llm_error(model_path: str, error_type: str):
        """Record LLM error."""
        llm_errors_total.labels(
            model_path=model_path,
            error_type=error_type
        ).inc()
    
    @staticmethod
    @contextmanager
    def track_llm_inference(model_path: str, context_length: int):
        """Context manager to track complete LLM inference lifecycle."""
        MetricsCollector.increment_llm_concurrent_requests(model_path)
        status = "success"
        
        try:
            with MetricsCollector.time_llm_inference(model_path, context_length):
                yield
        except Exception as e:
            status = "failed"
            # Categorize error type
            error_type = "unknown"
            if "memory" in str(e).lower() or "oom" in str(e).lower():
                error_type = "oom"
            elif "timeout" in str(e).lower():
                error_type = "timeout"
            elif "model" in str(e).lower():
                error_type = "model_error"
            elif "validation" in str(e).lower():
                error_type = "validation_error"
            
            MetricsCollector.record_llm_error(model_path, error_type)
            raise
        finally:
            MetricsCollector.decrement_llm_concurrent_requests(model_path)
            MetricsCollector.record_llm_inference_request(model_path, status)
    
    # Report generation metrics methods
    @staticmethod
    def record_report_generation_request(project_id: str, report_type: str, status: str):
        """Record a report generation request."""
        report_generation_requests_total.labels(
            project_id=project_id,
            report_type=report_type,
            status=status
        ).inc()
    
    @staticmethod
    @contextmanager
    def time_report_generation(project_id: str, report_type: str):
        """Time a report generation operation."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            report_generation_duration_seconds.labels(
                project_id=project_id,
                report_type=report_type
            ).observe(duration)
    
    @staticmethod
    def record_report_file_size(report_type: str, file_size_bytes: int):
        """Record report file size."""
        report_file_size_bytes.labels(report_type=report_type).observe(file_size_bytes)
    
    @staticmethod
    def record_report_stories_included(project_id: str, report_type: str, story_count: int):
        """Record number of stories included in report."""
        report_stories_included.labels(
            project_id=project_id,
            report_type=report_type
        ).observe(story_count)
    
    @staticmethod
    def record_report_cache_hit(project_id: str, report_type: str):
        """Record a report cache hit."""
        report_cache_hits_total.labels(
            project_id=project_id,
            report_type=report_type
        ).inc()
    
    @staticmethod
    def record_report_cache_miss(project_id: str, report_type: str):
        """Record a report cache miss."""
        report_cache_misses_total.labels(
            project_id=project_id,
            report_type=report_type
        ).inc()
    
    @staticmethod
    @contextmanager
    def time_report_template_rendering(template_name: str):
        """Time report template rendering."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            report_template_rendering_duration_seconds.labels(
                template_name=template_name
            ).observe(duration)
    
    @staticmethod
    @contextmanager
    def time_report_data_aggregation(project_id: str):
        """Time report data aggregation."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            report_data_aggregation_duration_seconds.labels(
                project_id=project_id
            ).observe(duration)
    
    @staticmethod
    def increment_report_active_generations(report_type: str):
        """Increment active report generations."""
        report_active_generations.labels(report_type=report_type).inc()
    
    @staticmethod
    def decrement_report_active_generations(report_type: str):
        """Decrement active report generations."""
        report_active_generations.labels(report_type=report_type).dec()
    
    @staticmethod
    def set_report_queue_size(queue_size: int):
        """Set report queue size."""
        report_queue_size.set(queue_size)
    
    @staticmethod
    def record_report_complexity_score(project_id: str, report_type: str, complexity: int):
        """Record report complexity score."""
        report_complexity_score.labels(
            project_id=project_id,
            report_type=report_type
        ).observe(complexity)
    
    @staticmethod
    def record_report_download(project_id: str, report_type: str, user_agent: str):
        """Record a report download."""
        report_user_downloads_total.labels(
            project_id=project_id,
            report_type=report_type,
            user_agent=user_agent
        ).inc()
    
    @staticmethod
    def record_report_expiration_cleanup(report_type: str):
        """Record an expired report cleanup."""
        report_expiration_cleanups_total.labels(report_type=report_type).inc()
    
    @staticmethod
    def set_report_storage_usage(storage_bytes: int):
        """Set total report storage usage."""
        report_storage_usage_bytes.set(storage_bytes)
    
    @staticmethod
    def record_report_error(project_id: str, report_type: str, error_type: str):
        """Record a report generation error."""
        report_errors_total.labels(
            project_id=project_id,
            report_type=report_type,
            error_type=error_type
        ).inc()
    
    @staticmethod
    @contextmanager
    def track_report_generation(project_id: str, report_type: str):
        """Context manager to track complete report generation lifecycle."""
        MetricsCollector.increment_report_active_generations(report_type)
        status = "success"
        
        try:
            with MetricsCollector.time_report_generation(project_id, report_type):
                yield
        except Exception as e:
            status = "failed"
            # Categorize error type
            error_type = "unknown"
            if "template" in str(e).lower():
                error_type = "template_error"
            elif "data" in str(e).lower() or "query" in str(e).lower():
                error_type = "data_error"
            elif "file" in str(e).lower() or "io" in str(e).lower():
                error_type = "file_error"
            elif "timeout" in str(e).lower():
                error_type = "timeout"
            
            MetricsCollector.record_report_error(project_id, report_type, error_type)
            raise
        finally:
            MetricsCollector.decrement_report_active_generations(report_type)
            MetricsCollector.record_report_generation_request(project_id, report_type, status)
    
    # Quality evolution monitoring methods
    @staticmethod
    def record_quality_score_change(project_id: str, story_id: str, old_score: Optional[int], new_score: Optional[int]):
        """Record a quality score change."""
        if old_score is None or new_score is None:
            change_type = "no_change"
        elif new_score > old_score:
            change_type = "improvement"
        elif new_score < old_score:
            change_type = "regression"
        else:
            change_type = "no_change"
        
        quality_score_changes_total.labels(
            project_id=project_id,
            story_id=story_id,
            change_type=change_type
        ).inc()
        
        # Record score delta distribution
        if old_score is not None and new_score is not None:
            delta = new_score - old_score
            change_direction = "positive" if delta > 0 else "negative" if delta < 0 else "neutral"
            if change_direction != "neutral":
                quality_score_delta_distribution.labels(
                    project_id=project_id,
                    change_direction=change_direction
                ).observe(abs(delta))
    
    @staticmethod
    def set_quality_improvement_rate(project_id: str, time_window: str, rate: float):
        """Set quality improvement rate."""
        quality_improvement_rate.labels(
            project_id=project_id,
            time_window=time_window
        ).set(rate)
    
    @staticmethod
    def set_quality_regression_rate(project_id: str, time_window: str, rate: float):
        """Set quality regression rate."""
        quality_regression_rate.labels(
            project_id=project_id,
            time_window=time_window
        ).set(rate)
    
    @staticmethod
    def record_quality_score_distribution(project_id: str, score: int):
        """Record current quality score for distribution."""
        if 1 <= score <= 5:
            quality_score_distribution.labels(project_id=project_id).observe(score)
    
    @staticmethod
    def record_analysis_frequency(project_id: str, analysis_count: int):
        """Record analysis frequency for a story."""
        analysis_frequency_per_story.labels(project_id=project_id).observe(analysis_count)
    
    @staticmethod
    def set_quality_trend_slope(project_id: str, feature_id: str, slope: float):
        """Set quality trend slope for a feature."""
        quality_trend_slope.labels(
            project_id=project_id,
            feature_id=feature_id
        ).set(slope)
    
    @staticmethod
    def set_stories_analyzed_recently(project_id: str, time_window: str, count: int):
        """Set count of stories analyzed recently."""
        stories_analyzed_recently_total.labels(
            project_id=project_id,
            time_window=time_window
        ).set(count)
    
    @staticmethod
    def record_quality_alert(project_id: str, alert_type: str):
        """Record a quality alert being triggered."""
        quality_alerts_triggered_total.labels(
            project_id=project_id,
            alert_type=alert_type
        ).inc()
    
    @staticmethod
    def record_time_between_analyses(project_id: str, seconds: int):
        """Record time between analyses."""
        average_time_between_analyses_seconds.labels(project_id=project_id).observe(seconds)
    
    @staticmethod
    def set_quality_volatility_score(project_id: str, story_id: str, volatility: float):
        """Set quality volatility score for a story."""
        quality_volatility_score.labels(
            project_id=project_id,
            story_id=story_id
        ).set(volatility)
    
    @staticmethod
    def set_most_improved_stories_count(project_id: str, threshold: str, count: int):
        """Set count of most improved stories."""
        most_improved_stories_count.labels(
            project_id=project_id,
            improvement_threshold=threshold
        ).set(count)
    
    @staticmethod
    def set_most_regressed_stories_count(project_id: str, threshold: str, count: int):
        """Set count of most regressed stories."""
        most_regressed_stories_count.labels(
            project_id=project_id,
            regression_threshold=threshold
        ).set(count)
    
    @staticmethod
    def set_quality_consistency_score(project_id: str, consistency: float):
        """Set quality consistency score."""
        quality_consistency_score.labels(project_id=project_id).set(consistency)
    
    @staticmethod
    def record_reanalysis_trigger(project_id: str, trigger_reason: str):
        """Record a reanalysis trigger."""
        reanalysis_trigger_reasons_total.labels(
            project_id=project_id,
            trigger_reason=trigger_reason
        ).inc()
    
    # NFR Generation metrics methods
    @staticmethod
    def record_nfr_generation_success(story_id: str, nfr_count: int):
        """Record successful NFR generation."""
        nfr_generation_requests_total.labels(
            story_id=story_id,
            status="success"
        ).inc()
        
        nfr_generated_count.labels(story_id=story_id).observe(nfr_count)
    
    @staticmethod
    def record_nfr_generation_failure(story_id: str, error: str):
        """Record failed NFR generation."""
        status = "fallback" if "fallback" in error.lower() else "failure"
        nfr_generation_requests_total.labels(
            story_id=story_id,
            status=status
        ).inc()
    
    @staticmethod
    def record_nfr_category(category: str):
        """Record NFR category distribution."""
        nfr_categories_distribution.labels(category=category).inc()
    
    @staticmethod
    @contextmanager
    def time_nfr_generation(story_id: str):
        """Time NFR generation duration."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            nfr_generation_duration_seconds.labels(story_id=story_id).observe(duration)
    
    # Test Case Generation metrics methods
    @staticmethod
    def record_test_case_generation_success(story_id: str, test_case_count: int):
        """Record successful test case generation."""
        test_case_generation_requests_total.labels(
            story_id=story_id,
            status="success"
        ).inc()
        
        test_cases_generated_count.labels(story_id=story_id).observe(test_case_count)
    
    @staticmethod
    def record_test_case_generation_failure(story_id: str, error: str):
        """Record failed test case generation."""
        status = "fallback" if "fallback" in error.lower() else "failure"
        test_case_generation_requests_total.labels(
            story_id=story_id,
            status=status
        ).inc()
    
    @staticmethod
    def record_test_case_type(test_type: str):
        """Record test case type distribution."""
        test_case_types_distribution.labels(test_type=test_type).inc()
    
    @staticmethod
    @contextmanager
    def time_test_case_generation(story_id: str):
        """Time test case generation duration."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            test_case_generation_duration_seconds.labels(story_id=story_id).observe(duration)


def start_metrics_server(port: int = 8001):
    """Start Prometheus metrics HTTP server."""
    try:
        start_http_server(port)
        print(f"Metrics server started on port {port}")
    except Exception as e:
        print(f"Failed to start metrics server: {e}")


def get_metrics_summary() -> Dict[str, any]:
    """Get a summary of current metrics for debugging."""
    from prometheus_client import REGISTRY
    
    summary = {}
    
    for collector in REGISTRY._collector_to_names:
        for metric in collector.collect():
            metric_name = metric.name
            metric_type = metric.type
            
            if metric_type == 'counter':
                total_value = sum(sample.value for sample in metric.samples)
                summary[metric_name] = {
                    'type': 'counter',
                    'total': total_value,
                    'samples': len(metric.samples)
                }
            elif metric_type == 'gauge':
                if metric.samples:
                    current_value = metric.samples[-1].value
                    summary[metric_name] = {
                        'type': 'gauge',
                        'current': current_value
                    }
            elif metric_type == 'histogram':
                sample_count = sum(
                    sample.value for sample in metric.samples 
                    if sample.name.endswith('_count')
                )
                summary[metric_name] = {
                    'type': 'histogram',
                    'sample_count': sample_count
                }
    
    return summary

# INVEST Analysis Metrics
invest_analysis_requests_total = Counter(
    'invest_analysis_requests_total',
    'Total number of INVEST analysis requests',
    ['status', 'penalty_applied']  # status: success, failed, timeout; penalty_applied: true, false
)

invest_analysis_duration_seconds = Histogram(
    'invest_analysis_duration_seconds',
    'Duration of INVEST analysis requests',
    ['has_acceptance_criteria'],  # has_acceptance_criteria: true, false
    buckets=[1.0, 5.0, 10.0, 30.0, 60.0, 120.0, 300.0]
)

invest_scores_histogram = Histogram(
    'invest_scores',
    'Distribution of individual INVEST criterion scores',
    ['criterion'],  # criterion: independent, negotiable, valuable, estimable, small, testable
    buckets=[1, 2, 3, 4, 5]
)

invest_overall_scores_histogram = Histogram(
    'invest_overall_scores',
    'Distribution of overall INVEST scores',
    ['has_acceptance_criteria'],
    buckets=[1, 2, 3, 4, 5]
)

stories_without_acceptance_criteria_total = Counter(
    'stories_without_acceptance_criteria_total',
    'Total number of stories without acceptance criteria',
    ['project', 'penalty_reason']
)

invest_penalty_applications_total = Counter(
    'invest_penalty_applications_total',
    'Total number of INVEST penalty applications',
    ['penalty_type', 'penalty_reason']  # penalty_type: score_cap, score_reduction
)

invest_quality_levels_total = Counter(
    'invest_quality_levels_total',
    'Total count of stories by INVEST quality level',
    ['quality_level', 'project']  # quality_level: excellent, good, average, poor, critical
)

# Incremental Sync Metrics
incremental_sync_requests_total = Counter(
    'incremental_sync_requests_total',
    'Total number of incremental sync requests',
    ['project', 'sync_type', 'status']  # sync_type: incremental, full; status: success, failed
)

incremental_sync_duration_seconds = Histogram(
    'incremental_sync_duration_seconds',
    'Duration of incremental sync operations',
    ['project', 'sync_type'],
    buckets=[10.0, 30.0, 60.0, 120.0, 300.0, 600.0, 1200.0, 3600.0]
)

incremental_sync_items_processed = Histogram(
    'incremental_sync_items_processed',
    'Number of items processed in incremental sync',
    ['project', 'sync_type'],
    buckets=[1, 5, 10, 25, 50, 100, 250, 500, 1000, 2500]
)

incremental_sync_change_detection_ratio = Histogram(
    'incremental_sync_change_detection_ratio',
    'Ratio of changed items to total items checked',
    ['project'],
    buckets=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
)

incremental_sync_errors_total = Counter(
    'incremental_sync_errors_total',
    'Total number of incremental sync errors',
    ['project', 'error_type']  # error_type: ado_api, change_detection, processing, database
)

sync_history_records_total = Gauge(
    'sync_history_records_total',
    'Total number of sync history records',
    ['project', 'status']  # status: completed, failed, running
)

# INVEST Dashboard Metrics
invest_dashboard_generation_requests_total = Counter(
    'invest_dashboard_generation_requests_total',
    'Total number of INVEST dashboard generation requests',
    ['project', 'status']
)

invest_dashboard_generation_duration_seconds = Histogram(
    'invest_dashboard_generation_duration_seconds',
    'Duration of INVEST dashboard generation',
    ['project'],
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0, 60.0]
)

invest_health_scores = Histogram(
    'invest_health_scores',
    'Distribution of INVEST health scores for projects',
    ['project'],
    buckets=[0, 20, 40, 60, 80, 100]
)


class INVESTMetricsCollector:
    """Collector for INVEST-specific metrics."""
    
    @staticmethod
    def record_invest_analysis(
        duration_seconds: float,
        success: bool,
        has_acceptance_criteria: bool,
        penalty_applied: bool = False,
        penalty_reason: Optional[str] = None
    ):
        """Record INVEST analysis metrics."""
        status = "success" if success else "failed"
        
        invest_analysis_requests_total.labels(
            status=status,
            penalty_applied=str(penalty_applied).lower()
        ).inc()
        
        invest_analysis_duration_seconds.labels(
            has_acceptance_criteria=str(has_acceptance_criteria).lower()
        ).observe(duration_seconds)
        
        if penalty_applied and penalty_reason:
            invest_penalty_applications_total.labels(
                penalty_type="score_cap",
                penalty_reason=penalty_reason
            ).inc()
    
    @staticmethod
    def record_invest_scores(
        invest_scores: Dict[str, int],
        overall_score: int,
        has_acceptance_criteria: bool,
        quality_level: str,
        project_name: Optional[str] = None
    ):
        """Record INVEST scores distribution."""
        # Record individual criterion scores
        for criterion, score in invest_scores.items():
            if score is not None:
                invest_scores_histogram.labels(criterion=criterion).observe(score)
        
        # Record overall score
        invest_overall_scores_histogram.labels(
            has_acceptance_criteria=str(has_acceptance_criteria).lower()
        ).observe(overall_score)
        
        # Record quality level
        invest_quality_levels_total.labels(
            quality_level=quality_level,
            project=project_name or "unknown"
        ).inc()
    
    @staticmethod
    def record_missing_acceptance_criteria(
        project_name: str,
        penalty_reason: str = "missing_acceptance_criteria"
    ):
        """Record stories without acceptance criteria."""
        stories_without_acceptance_criteria_total.labels(
            project=project_name,
            penalty_reason=penalty_reason
        ).inc()
    
    @staticmethod
    def record_incremental_sync(
        project_name: str,
        sync_type: str,
        duration_seconds: float,
        items_checked: int,
        items_changed: int,
        items_processed: int,
        success: bool,
        error_type: Optional[str] = None
    ):
        """Record incremental sync metrics."""
        status = "success" if success else "failed"
        
        incremental_sync_requests_total.labels(
            project=project_name,
            sync_type=sync_type,
            status=status
        ).inc()
        
        incremental_sync_duration_seconds.labels(
            project=project_name,
            sync_type=sync_type
        ).observe(duration_seconds)
        
        incremental_sync_items_processed.labels(
            project=project_name,
            sync_type=sync_type
        ).observe(items_processed)
        
        # Record change detection ratio
        if items_checked > 0:
            change_ratio = items_changed / items_checked
            incremental_sync_change_detection_ratio.labels(
                project=project_name
            ).observe(change_ratio)
        
        # Record errors
        if not success and error_type:
            incremental_sync_errors_total.labels(
                project=project_name,
                error_type=error_type
            ).inc()
    
    @staticmethod
    def record_dashboard_generation(
        project_name: str,
        duration_seconds: float,
        success: bool,
        health_score: Optional[float] = None
    ):
        """Record INVEST dashboard generation metrics."""
        status = "success" if success else "failed"
        
        invest_dashboard_generation_requests_total.labels(
            project=project_name,
            status=status
        ).inc()
        
        invest_dashboard_generation_duration_seconds.labels(
            project=project_name
        ).observe(duration_seconds)
        
        if health_score is not None:
            invest_health_scores.labels(
                project=project_name
            ).observe(health_score)
    
    @staticmethod
    def update_sync_history_gauge(project_name: str, status_counts: Dict[str, int]):
        """Update sync history record counts."""
        for status, count in status_counts.items():
            sync_history_records_total.labels(
                project=project_name,
                status=status
            ).set(count)


class IncrementalSyncMetricsCollector:
    """Collector for incremental sync specific metrics."""
    
    @staticmethod
    @contextmanager
    def time_sync_operation(project_name: str, sync_type: str):
        """Context manager to time sync operations."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            incremental_sync_duration_seconds.labels(
                project=project_name,
                sync_type=sync_type
            ).observe(duration)
    
    @staticmethod
    def record_change_detection_performance(
        project_name: str,
        items_checked: int,
        items_with_changes: int,
        detection_duration_seconds: float
    ):
        """Record change detection performance metrics."""
        if items_checked > 0:
            change_ratio = items_with_changes / items_checked
            incremental_sync_change_detection_ratio.labels(
                project=project_name
            ).observe(change_ratio)
        
        # Could add change detection duration metric if needed
        # change_detection_duration_seconds.labels(project=project_name).observe(detection_duration_seconds)


# Enhanced MetricsCollector with INVEST support
class MetricsCollector:
    """Enhanced metrics collector with INVEST and incremental sync support."""
    
    # Existing methods remain the same...
    
    @staticmethod
    def record_sync_request(client: str, project: str, status: str):
        """Record sync request."""
        sync_requests_total.labels(client=client, project=project, status=status).inc()
    
    @staticmethod
    @contextmanager
    def time_sync_batch(client: str, project: str):
        """Time sync batch processing."""
        start_time = time.time()
        try:
            yield
        finally:
            duration = time.time() - start_time
            sync_batch_seconds.labels(client=client, project=project).observe(duration)
    
    @staticmethod
    def record_story_processed(client: str, project: str, operation: str):
        """Record story processing."""
        stories_processed_total.labels(client=client, project=project, operation=operation).inc()
    
    @staticmethod
    def record_ado_request(status: str, operation: str, organization: str, duration: float):
        """Record ADO API request."""
        ado_http_requests_total.labels(status=status, operation=operation, organization=organization).inc()
        ado_request_duration_seconds.labels(operation=operation, organization=organization).observe(duration)
    
    @staticmethod
    def record_ado_rate_limit(organization: str):
        """Record ADO rate limit hit."""
        ado_rate_limit_hits_total.labels(organization=organization).inc()
    
    @staticmethod
    def record_analysis_request(model: str, status: str, duration: float):
        """Record analysis request."""
        analysis_requests_total.labels(model=model, status=status).inc()
        analysis_duration_seconds.labels(model=model).observe(duration)
    
    @staticmethod
    def record_story_analyzed(reason: str, model: str, score: Optional[int] = None):
        """Record story analysis."""
        stories_analyzed_total.labels(reason=reason, model=model).inc()
        if score is not None:
            analysis_scores_histogram.labels(model=model).observe(score)
    
    # New INVEST-specific methods
    invest = INVESTMetricsCollector
    incremental_sync = IncrementalSyncMetricsCollector


def start_metrics_server(port: int = 8001):
    """Start Prometheus metrics server."""
    start_http_server(port)
    print(f"Metrics server started on port {port}")


# Export the enhanced collector
metrics_collector = MetricsCollector()    # I
ncremental Sync Monitoring Methods
    
    @staticmethod
    def record_sync_started(project_id: int, sync_type: str):
        """Record when a sync operation starts."""
        sync_requests_total.labels(
            client="system", 
            project=str(project_id), 
            status="started"
        ).inc()
        
        # Record sync type specific metrics
        if hasattr(MetricsCollector, '_sync_type_counter'):
            MetricsCollector._sync_type_counter.labels(
                project_id=str(project_id),
                sync_type=sync_type
            ).inc()
    
    @staticmethod
    def record_sync_completed(
        project_id: int, 
        sync_type: str, 
        duration_seconds: float,
        processed_items: int,
        error_items: int
    ):
        """Record successful sync completion."""
        sync_requests_total.labels(
            client="system", 
            project=str(project_id), 
            status="completed"
        ).inc()
        
        # Record duration
        sync_batch_seconds.labels(
            client="system", 
            project=str(project_id)
        ).observe(duration_seconds)
        
        # Record items processed
        stories_processed_total.labels(
            client="system", 
            project=str(project_id), 
            operation="sync_processed"
        ).inc(processed_items)
        
        # Record errors if any
        if error_items > 0:
            stories_processed_total.labels(
                client="system", 
                project=str(project_id), 
                operation="sync_errors"
            ).inc(error_items)
    
    @staticmethod
    def record_sync_failed(project_id: int, sync_type: str, error: str):
        """Record sync failure."""
        sync_requests_total.labels(
            client="system", 
            project=str(project_id), 
            status="failed"
        ).inc()
    
    @staticmethod
    def record_change_detection_accuracy(project_id: int, accuracy: float):
        """Record change detection accuracy."""
        # This would need a new metric defined above
        pass
    
    @staticmethod
    def record_incremental_sync_efficiency(
        project_id: int, 
        items_checked: int, 
        items_changed: int,
        duration_seconds: float
    ):
        """Record incremental sync efficiency metrics."""
        efficiency_ratio = items_changed / items_checked if items_checked > 0 else 0
        
        # Record efficiency - this would need new metrics defined
        # For now, use existing metrics
        stories_processed_total.labels(
            client="system", 
            project=str(project_id), 
            operation="incremental_checked"
        ).inc(items_checked)
        
        stories_processed_total.labels(
            client="system", 
            project=str(project_id), 
            operation="incremental_changed"
        ).inc(items_changed)
    
    @staticmethod
    def record_sync_api_performance(
        project_id: int,
        api_calls: int,
        avg_response_time_ms: float,
        cache_hit_rate: float
    ):
        """Record API performance metrics for sync operations."""
        # Record API calls
        ado_http_requests_total.labels(
            status="success", 
            operation="sync_batch", 
            organization="system"
        ).inc(api_calls)
        
        # Record response time
        ado_request_duration_seconds.labels(
            operation="sync_batch", 
            organization="system"
        ).observe(avg_response_time_ms / 1000.0)  # Convert to seconds


# Additional sync-specific metrics (to be added to the top of the file)
"""
# Add these metrics to the top of the file with other metric definitions:

incremental_sync_efficiency_ratio = Histogram(
    'incremental_sync_efficiency_ratio',
    'Ratio of changed items to total items checked in incremental sync',
    ['project_id'],
    buckets=[0.01, 0.05, 0.1, 0.2, 0.3, 0.5, 0.7, 1.0]
)

sync_change_detection_accuracy = Histogram(
    'sync_change_detection_accuracy',
    'Accuracy of change detection in incremental sync',
    ['project_id'],
    buckets=[0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.99, 1.0]
)

sync_type_distribution = Counter(
    'sync_type_distribution',
    'Distribution of sync types executed',
    ['project_id', 'sync_type']  # sync_type: full, incremental
)

sync_failure_reasons = Counter(
    'sync_failure_reasons',
    'Reasons for sync failures',
    ['project_id', 'failure_reason']
)

sync_items_per_second = Histogram(
    'sync_items_per_second',
    'Processing rate of sync operations',
    ['project_id', 'sync_type'],
    buckets=[1, 5, 10, 25, 50, 100, 200, 500, 1000]
)

sync_cache_hit_rate = Histogram(
    'sync_cache_hit_rate',
    'Cache hit rate during sync operations',
    ['project_id'],
    buckets=[0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0]
)
"""