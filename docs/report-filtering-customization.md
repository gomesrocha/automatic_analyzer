# Report Filtering and Customization Guide

This document describes the advanced filtering and customization features available in ADO Sync Analyzer V2's report generation system.

## Overview

The report system now supports comprehensive filtering and customization options that allow users to:

- Filter stories by date range, score, feature, work item type, and state
- Customize report appearance with different color schemes
- Group and sort data in multiple ways
- Limit the number of stories per feature
- Generate reports in multiple formats (HTML, JSON)
- Manage report files with automated cleanup and organization

## Report Filtering

### Available Filters

#### Date Range Filtering
```python
filters = ReportFilters(
    date_from=datetime(2025, 1, 1),
    date_to=datetime(2025, 12, 31)
)
```

#### Score Filtering
```python
filters = ReportFilters(
    min_score=3,        # Minimum quality score (1-5)
    max_score=5,        # Maximum quality score (1-5)
    include_unanalyzed=False  # Exclude stories without analysis
)
```

#### Feature Filtering
```python
filters = ReportFilters(
    feature_id=123,                    # Single feature
    feature_ids=[123, 456, 789]        # Multiple features
)
```

#### Work Item Type Filtering
```python
filters = ReportFilters(
    work_item_types=[\"User Story\", \"Bug\", \"Task\"]
)
```

#### State Filtering
```python
filters = ReportFilters(
    states=[\"Active\", \"New\", \"Resolved\"]
)
```

### Combined Filtering
```python
comprehensive_filters = ReportFilters(
    date_from=datetime.now() - timedelta(days=30),
    date_to=datetime.now(),
    min_score=3,
    feature_ids=[1, 2, 3],
    work_item_types=[\"User Story\"],
    states=[\"Active\", \"New\"],
    include_unanalyzed=True
)
```

## Report Customization

### Basic Customization
```python
customization = ReportCustomization(
    title=\"Custom Quality Report\",
    description=\"A detailed analysis of story quality metrics\",
    include_evolution=True,
    include_feature_breakdown=True,
    include_story_details=True
)
```

### Grouping Options

#### Group by Score
```python
customization = ReportCustomization(
    group_by=\"score\",
    sort_by=\"score\",
    sort_order=\"desc\"
)
```

Groups stories into score ranges:
- Excellent (5)
- Good (4)
- Average (3)
- Poor (2)
- Very Poor (1)
- Unanalyzed

#### Group by State
```python
customization = ReportCustomization(
    group_by=\"state\",
    sort_by=\"title\",
    sort_order=\"asc\"
)
```

#### Group by Work Item Type
```python
customization = ReportCustomization(
    group_by=\"work_item_type\",
    sort_by=\"date\",
    sort_order=\"desc\"
)
```

### Sorting Options

Available sort fields:
- `title` - Story title (alphabetical)
- `score` - Quality score (numerical)
- `date` - Last changed date
- `state` - Story state
- `ado_id` - ADO work item ID

Sort orders:
- `asc` - Ascending
- `desc` - Descending

### Story Limits
```python
customization = ReportCustomization(
    max_stories_per_feature=10  # Limit to top 10 stories per feature
)
```

When limiting stories, the system automatically selects the highest-scoring stories first.

### Color Schemes

#### Default Theme
```python
customization = ReportCustomization(
    color_scheme=\"default\"
)
```

#### Dark Theme
```python
customization = ReportCustomization(
    color_scheme=\"dark\"
)
```

#### Light Theme
```python
customization = ReportCustomization(
    color_scheme=\"light\"
)
```

#### High Contrast Theme
```python
customization = ReportCustomization(
    color_scheme=\"high-contrast\"
)
```

## API Usage

### Generate Filtered HTML Report
```http
GET /reports/projects/1/html?min_score=4&include_unanalyzed=false&group_by=score&sort_by=score&sort_order=desc
```

### Generate Custom Report Asynchronously
```http
POST /reports/projects/1/generate
Content-Type: application/json

{
    \"report_type\": \"html\",
    \"filters\": {
        \"date_from\": \"2025-01-01T00:00:00Z\",
        \"date_to\": \"2025-12-31T23:59:59Z\",
        \"min_score\": 3,
        \"work_item_types\": [\"User Story\", \"Bug\"],
        \"include_unanalyzed\": true
    },
    \"customization\": {
        \"title\": \"Q4 Quality Report\",
        \"description\": \"Quality analysis for Q4 deliverables\",
        \"group_by\": \"feature\",
        \"sort_by\": \"score\",
        \"sort_order\": \"desc\",
        \"color_scheme\": \"dark\",
        \"max_stories_per_feature\": 15
    }
}
```

### Preview Report
```http
POST /reports/projects/1/preview
Content-Type: application/json

{
    \"filters\": {
        \"min_score\": 4,
        \"include_unanalyzed\": false
    }
}
```

Response:
```json
{
    \"metrics\": {
        \"total_stories\": 45,
        \"analyzed_stories\": 42,
        \"avg_score\": 4.2,
        \"coverage_percentage\": 93.3
    },
    \"estimated_file_size_kb\": 156,
    \"estimated_generation_time_seconds\": 8,
    \"stories_sample\": [...]
}
```

## File Management

### Storage Usage
```http
GET /reports/storage/usage
```

### Cleanup Expired Reports
```http
POST /reports/storage/cleanup?max_age_days=30
```

### Organize Files by Date
```http
POST /reports/storage/organize
```

### Validate File Integrity
```http
GET /reports/storage/validate
```

### Repair File Issues
```http
POST /reports/storage/repair
```

## Best Practices

### Performance Optimization

1. **Use Specific Filters**: Apply filters to reduce the dataset size
   ```python
   # Good: Specific date range and score filter
   filters = ReportFilters(
       date_from=datetime.now() - timedelta(days=30),
       min_score=3
   )
   
   # Avoid: No filters on large datasets
   ```

2. **Limit Stories per Feature**: For large projects, limit stories
   ```python
   customization = ReportCustomization(
       max_stories_per_feature=20
   )
   ```

3. **Use Preview**: Check report size before generation
   ```python
   preview = await report_generator.preview_project_report(
       project_id=1,
       filters=filters
   )
   
   if preview['estimated_file_size_kb'] > 5000:
       # Consider adding more filters
   ```

### Report Organization

1. **Use Descriptive Titles**:
   ```python
   customization = ReportCustomization(
       title=\"Sprint 23 - High Priority Issues\",
       description=\"Analysis of critical and high priority stories for Sprint 23\"
   )
   ```

2. **Group Logically**:
   - Use `group_by=\"score\"` for quality reviews
   - Use `group_by=\"state\"` for workflow analysis
   - Use `group_by=\"feature\"` for feature-based reviews

3. **Sort Appropriately**:
   - Sort by score for quality focus
   - Sort by date for timeline analysis
   - Sort by title for alphabetical organization

### File Management

1. **Regular Cleanup**: Set up automated cleanup
   ```bash
   # Clean up reports older than 30 days
   curl -X POST \"http://localhost:8000/reports/storage/cleanup?max_age_days=30\"
   ```

2. **Monitor Storage**: Check usage regularly
   ```bash
   curl \"http://localhost:8000/reports/storage/usage\"
   ```

3. **Organize Files**: Use date-based organization for large volumes
   ```bash
   curl -X POST \"http://localhost:8000/reports/storage/organize\"
   ```

## Examples

### Executive Summary Report
```python
executive_filters = ReportFilters(
    date_from=datetime.now() - timedelta(days=90),
    min_score=1,  # Include all analyzed stories
    include_unanalyzed=False
)

executive_customization = ReportCustomization(
    title=\"Executive Quality Summary\",
    description=\"90-day quality overview for executive review\",
    group_by=\"score\",
    sort_by=\"score\",
    sort_order=\"desc\",
    max_stories_per_feature=5,
    color_scheme=\"light\",
    include_story_details=False  # High-level overview only
)
```

### Developer Deep Dive Report
```python
developer_filters = ReportFilters(
    feature_ids=[specific_feature_id],
    include_unanalyzed=True
)

developer_customization = ReportCustomization(
    title=\"Feature Deep Dive Analysis\",
    description=\"Detailed analysis for development team review\",
    group_by=\"feature\",
    sort_by=\"score\",
    sort_order=\"asc\",  # Show lowest scores first
    include_evolution=True,
    include_story_details=True,
    color_scheme=\"default\"
)
```

### Quality Trend Report
```python
trend_filters = ReportFilters(
    date_from=datetime.now() - timedelta(days=30),
    date_to=datetime.now(),
    min_score=1
)

trend_customization = ReportCustomization(
    title=\"30-Day Quality Trends\",
    description=\"Quality evolution over the past 30 days\",
    group_by=\"feature\",
    sort_by=\"date\",
    sort_order=\"desc\",
    include_evolution=True,
    color_scheme=\"default\"
)
```

## Troubleshooting

### Common Issues

1. **Large File Sizes**:
   - Use more specific filters
   - Limit stories per feature
   - Consider JSON format for data processing

2. **Slow Generation**:
   - Reduce date range
   - Filter by specific features
   - Use preview to estimate time

3. **Missing Data**:
   - Check `include_unanalyzed` setting
   - Verify filter criteria
   - Use preview to validate filters

4. **File Not Found**:
   - Run file integrity validation
   - Check storage cleanup settings
   - Verify file permissions

### Error Messages

- **\"No stories found\"**: Filters are too restrictive
- **\"Report generation timeout\"**: Dataset too large, add filters
- **\"File integrity issues\"**: Run repair operation
- **\"Storage full\"**: Run cleanup operation

## Migration from V1

V1 reports are automatically compatible, but to use new features:

1. Update API calls to include filter parameters
2. Add customization objects to requests
3. Use new endpoints for file management
4. Update templates if using custom styling

## API Reference

See the complete API documentation for detailed endpoint specifications:

- `/reports/projects/{id}/html` - Direct HTML generation
- `/reports/projects/{id}/generate` - Async generation
- `/reports/projects/{id}/preview` - Report preview
- `/reports/storage/*` - File management endpoints
- `/reports/templates` - Template information
- `/reports/export-options` - Export capabilities

## Performance Metrics

Typical performance characteristics:

- **Small reports** (< 100 stories): 2-5 seconds
- **Medium reports** (100-1000 stories): 5-30 seconds  
- **Large reports** (1000+ stories): 30+ seconds

File sizes:
- **HTML reports**: ~2KB per story + 50KB base
- **JSON reports**: ~1KB per story + 10KB base

Storage recommendations:
- Clean up reports older than 30 days
- Organize files by date for > 1000 reports
- Monitor storage usage above 1GB