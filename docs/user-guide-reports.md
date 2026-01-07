# User Guide - Report Generation

## Overview

ADO Analyzer V2 provides powerful HTML report generation capabilities that help you visualize and analyze the quality of your User Stories. This guide will walk you through generating, customizing, and interpreting reports.

## Getting Started

### Prerequisites

- ADO Analyzer V2 running and configured
- At least one client with synchronized projects
- User Stories with completed analyses

### Basic Report Generation

#### 1. Generate Your First Report

```bash
# Generate a report for project ID 1
curl -X POST http://localhost:8000/api/reports/projects/1/generate

# Response:
{
  "report_id": "rpt_20241105_143022_proj1",
  "status": "generating",
  "project_id": 1,
  "estimated_completion": "2024-11-05T14:31:22Z"
}
```

#### 2. Check Report Status

```bash
# Check if report is ready
curl http://localhost:8000/api/reports/projects/1

# Response:
{
  "reports": [
    {
      "report_id": "rpt_20241105_143022_proj1",
      "status": "completed",
      "generated_at": "2024-11-05T14:30:45Z",
      "file_size_mb": 2.3,
      "stories_included": 45,
      "download_url": "/api/reports/projects/1/html/rpt_20241105_143022_proj1"
    }
  ]
}
```

#### 3. Download Report

```bash
# Download the HTML report
curl http://localhost:8000/api/reports/projects/1/html/rpt_20241105_143022_proj1 > project_report.html

# Open in browser
open project_report.html
```

## Report Features

### Executive Summary

Every report starts with an executive summary showing:

- **Overall Quality Score**: Average quality across all stories
- **Total Stories**: Number of stories analyzed
- **Quality Distribution**: Breakdown by score (1-5)
- **Recent Trends**: Quality changes over time

### Feature Analysis

Reports are organized by Features (formerly Epics):

- **Feature Overview**: Title, description, and summary metrics
- **Story Cards**: Individual story analysis with color-coded quality
- **Quality Indicators**: Visual indicators for SMART, Feasibility, Testability
- **Evolution Trends**: Arrows showing improvement/decline

### Quality Evolution Charts

Interactive charts showing:

- **Timeline View**: Quality changes over time
- **Trend Analysis**: Improvement and regression patterns
- **Comparison Views**: Before/after analysis comparisons

## Advanced Report Generation

### Custom Filters

Generate reports with specific filters:

```bash
# Report with date range filter
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "filters": {
      "date_from": "2024-10-01",
      "date_to": "2024-11-01",
      "min_quality_score": 3,
      "features": ["Feature A", "Feature B"]
    },
    "title": "Q4 Quality Report - High Quality Stories",
    "description": "Analysis of stories with quality score 3+ from Q4"
  }'
```

### Available Filters

| Filter | Type | Description | Example |
|--------|------|-------------|---------|
| `date_from` | Date | Start date for analysis period | `"2024-10-01"` |
| `date_to` | Date | End date for analysis period | `"2024-11-01"` |
| `min_quality_score` | Integer | Minimum quality score (1-5) | `3` |
| `max_quality_score` | Integer | Maximum quality score (1-5) | `4` |
| `features` | Array | Specific features to include | `["Login", "Dashboard"]` |
| `story_states` | Array | Story states to include | `["Active", "Resolved"]` |
| `include_evolution` | Boolean | Include evolution data | `true` |
| `group_by_feature` | Boolean | Group stories by feature | `true` |

### Report Templates

Choose from different report templates:

```bash
# Executive summary template
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "template": "executive_summary",
    "title": "Executive Quality Report"
  }'

# Detailed analysis template
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "template": "detailed_analysis",
    "include_recommendations": true
  }'

# Evolution focus template
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "template": "evolution_tracking",
    "evolution_period_days": 30
  }'
```

## Understanding Report Content

### Quality Scores

Reports use a 5-point quality scale:

- **5 - Excellent**: Well-defined, complete, testable stories
- **4 - Good**: Minor improvements needed
- **3 - Average**: Some issues but generally acceptable
- **2 - Poor**: Significant issues requiring attention
- **1 - Critical**: Major problems, needs immediate revision

### Color Coding

Reports use consistent color coding:

- 🟢 **Green (Score 5)**: Excellent quality
- 🟡 **Yellow-Green (Score 4)**: Good quality
- 🟡 **Yellow (Score 3)**: Average quality
- 🟠 **Orange (Score 2)**: Poor quality
- 🔴 **Red (Score 1)**: Critical issues

### Evolution Indicators

- ↗️ **Trending Up**: Quality improving over time
- ↘️ **Trending Down**: Quality declining over time
- ➡️ **Stable**: Quality consistent over time
- 🆕 **New**: Recently added story

### SMART Analysis Breakdown

Each story shows detailed SMART criteria analysis:

- **Specific**: Is the requirement clearly defined?
- **Measurable**: Can success be measured?
- **Achievable**: Is it realistic and feasible?
- **Relevant**: Does it align with business goals?
- **Time-bound**: Are there clear timelines?

## Report Management

### Listing Reports

```bash
# List all reports for a project
curl http://localhost:8000/api/reports/projects/1

# List reports with pagination
curl "http://localhost:8000/api/reports/projects/1?limit=10&offset=0"
```

### Report Metadata

Each report includes metadata:

```json
{
  "report_id": "rpt_20241105_143022_proj1",
  "project_id": 1,
  "project_name": "E-commerce Platform",
  "generated_at": "2024-11-05T14:30:45Z",
  "generated_by": "system",
  "status": "completed",
  "template": "standard",
  "filters_applied": {
    "date_from": "2024-10-01",
    "min_quality_score": 2
  },
  "statistics": {
    "total_stories": 45,
    "features_included": 8,
    "avg_quality_score": 3.2,
    "file_size_mb": 2.3,
    "generation_time_seconds": 12.5
  }
}
```

### Report Cleanup

Reports are automatically cleaned up after 30 days. To manually delete:

```bash
# Delete a specific report
curl -X DELETE http://localhost:8000/api/reports/projects/1/rpt_20241105_143022_proj1

# Clean up old reports
curl -X POST http://localhost:8000/api/reports/cleanup?older_than_days=7
```

## Best Practices

### 1. Regular Report Generation

- Generate weekly reports to track progress
- Use consistent filters for trend analysis
- Archive important reports before cleanup

### 2. Effective Filtering

- Use date ranges to focus on specific periods
- Filter by quality score to identify problem areas
- Group by feature for better organization

### 3. Report Sharing

- Export reports to PDF for stakeholder sharing
- Use descriptive titles and descriptions
- Include context in report descriptions

### 4. Performance Optimization

- Limit report scope for large projects (>500 stories)
- Use background generation for complex reports
- Cache frequently accessed reports

## Troubleshooting

### Common Issues

#### Report Generation Fails

```bash
# Check report status for errors
curl http://localhost:8000/api/reports/projects/1/rpt_failed_report

# Response might show:
{
  "status": "failed",
  "error": "Insufficient data: No stories found matching filters",
  "suggestions": [
    "Check if project has analyzed stories",
    "Verify filter criteria",
    "Ensure date range includes story data"
  ]
}
```

**Solutions:**
- Verify project has stories with completed analyses
- Check filter criteria aren't too restrictive
- Ensure date ranges include relevant data

#### Report Takes Too Long

**Solutions:**
- Use more restrictive filters to reduce scope
- Generate reports during off-peak hours
- Consider breaking large reports into smaller ones

#### Missing Data in Reports

**Solutions:**
- Ensure stories have been analyzed recently
- Check if evolution tracking is enabled
- Verify feature assignments are correct

### Getting Help

```bash
# Check system health
curl http://localhost:8000/health

# Check report system status
curl http://localhost:8000/health/reports

# View recent report metrics
curl http://localhost:8000/metrics | grep report_
```

## Examples

### Example 1: Weekly Quality Report

```bash
# Generate weekly report for active stories
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Weekly Quality Report - Week 45",
    "description": "Quality analysis for active stories in week 45",
    "filters": {
      "date_from": "2024-11-04",
      "date_to": "2024-11-10",
      "story_states": ["Active", "In Progress"],
      "include_evolution": true
    },
    "template": "standard"
  }'
```

### Example 2: Feature-Specific Report

```bash
# Generate report for specific features
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Authentication Features Quality Report",
    "description": "Quality analysis for authentication-related features",
    "filters": {
      "features": ["User Login", "Password Reset", "Two-Factor Auth"],
      "group_by_feature": true,
      "include_evolution": true
    },
    "template": "detailed_analysis"
  }'
```

### Example 3: Quality Improvement Report

```bash
# Generate report focusing on quality improvements
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Quality Improvement Analysis",
    "description": "Stories showing quality improvements over the last month",
    "filters": {
      "date_from": "2024-10-05",
      "evolution_filter": "improved",
      "min_score_delta": 1
    },
    "template": "evolution_tracking"
  }'
```

## API Reference

### Generate Report

```
POST /api/reports/projects/{project_id}/generate
```

**Request Body:**
```json
{
  "title": "string (optional)",
  "description": "string (optional)",
  "template": "standard|executive_summary|detailed_analysis|evolution_tracking",
  "filters": {
    "date_from": "YYYY-MM-DD",
    "date_to": "YYYY-MM-DD",
    "min_quality_score": 1-5,
    "max_quality_score": 1-5,
    "features": ["string"],
    "story_states": ["string"],
    "include_evolution": boolean,
    "group_by_feature": boolean
  }
}
```

### List Reports

```
GET /api/reports/projects/{project_id}
```

**Query Parameters:**
- `limit`: Number of reports to return (default: 20)
- `offset`: Number of reports to skip (default: 0)
- `status`: Filter by status (generating|completed|failed)

### Download Report

```
GET /api/reports/projects/{project_id}/html/{report_id}
```

### Delete Report

```
DELETE /api/reports/projects/{project_id}/{report_id}
```

---

This guide provides comprehensive information for generating and managing reports in ADO Analyzer V2. For additional help, consult the API documentation or contact your system administrator.