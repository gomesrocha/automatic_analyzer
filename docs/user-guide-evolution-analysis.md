# User Guide - Quality Evolution Analysis

## Overview

Quality Evolution Analysis in ADO Analyzer V2 helps you track how the quality of your User Stories changes over time. This powerful feature provides insights into quality trends, identifies improvement patterns, and highlights stories that need attention.

## Understanding Quality Evolution

### What is Quality Evolution?

Quality Evolution tracks changes in story quality scores over time, providing:

- **Historical Analysis**: See how quality has changed across multiple analyses
- **Trend Identification**: Identify improving, declining, or stable quality patterns
- **Change Attribution**: Understand what triggered quality changes
- **Predictive Insights**: Anticipate future quality trends

### Key Concepts

- **Analysis Version**: Each time a story is analyzed, it gets a new version number
- **Score Delta**: The difference between current and previous quality scores
- **Change Reason**: Why the analysis was triggered (content change, reanalysis, etc.)
- **Evolution Timeline**: Chronological view of all quality changes

## Getting Started

### Prerequisites

- Stories with multiple analyses (at least 2 analyses per story)
- Evolution tracking enabled (default in V2)
- Recent analysis data (within your tracking period)

### Basic Evolution Analysis

#### 1. View Project Evolution Overview

```bash
# Get evolution metrics for a project
curl http://localhost:8000/api/evolution/projects/1

# Response:
{
  "project_id": 1,
  "project_name": "E-commerce Platform",
  "period": {
    "from": "2024-10-05T00:00:00Z",
    "to": "2024-11-05T00:00:00Z",
    "days": 30
  },
  "summary": {
    "total_stories": 45,
    "analyzed_stories": 42,
    "stories_with_changes": 28,
    "improvement_rate": 0.35,
    "regression_rate": 0.15,
    "stable_rate": 0.50
  },
  "trends": {
    "overall_trend": "improving",
    "avg_score_change": 0.3,
    "quality_volatility": 0.8
  }
}
```

#### 2. View Individual Story Evolution

```bash
# Get evolution timeline for a specific story
curl http://localhost:8000/api/evolution/stories/123/timeline

# Response:
{
  "story_id": 123,
  "story_title": "User Login with Email",
  "evolution_summary": {
    "first_analysis": "2024-10-01T10:00:00Z",
    "last_analysis": "2024-11-05T14:30:00Z",
    "total_analyses": 5,
    "current_score": 4,
    "initial_score": 2,
    "total_improvement": 2,
    "trend": "improving"
  },
  "timeline": [
    {
      "version": 1,
      "analysis_date": "2024-10-01T10:00:00Z",
      "score": 2,
      "change_reason": "first_analysis",
      "score_delta": null,
      "previous_score": null
    },
    {
      "version": 2,
      "analysis_date": "2024-10-15T09:30:00Z",
      "score": 3,
      "change_reason": "content_changed",
      "score_delta": 1,
      "previous_score": 2
    },
    {
      "version": 3,
      "analysis_date": "2024-10-20T11:15:00Z",
      "score": 3,
      "change_reason": "reanalysis",
      "score_delta": 0,
      "previous_score": 3
    },
    {
      "version": 4,
      "analysis_date": "2024-11-01T16:45:00Z",
      "score": 4,
      "change_reason": "content_changed",
      "score_delta": 1,
      "previous_score": 3
    },
    {
      "version": 5,
      "analysis_date": "2024-11-05T14:30:00Z",
      "score": 4,
      "change_reason": "scheduled_reanalysis",
      "score_delta": 0,
      "previous_score": 4
    }
  ]
}
```

## Advanced Evolution Analysis

### Filtering Evolution Data

#### By Time Period

```bash
# Get evolution data for specific time period
curl "http://localhost:8000/api/evolution/projects/1?days=7"

# Get evolution data for custom date range
curl "http://localhost:8000/api/evolution/projects/1?from=2024-10-01&to=2024-10-31"
```

#### By Change Type

```bash
# Get only stories that improved
curl "http://localhost:8000/api/evolution/projects/1?change_type=improvement"

# Get only stories that regressed
curl "http://localhost:8000/api/evolution/projects/1?change_type=regression"

# Get stable stories (no significant changes)
curl "http://localhost:8000/api/evolution/projects/1?change_type=stable"
```

#### By Feature

```bash
# Get evolution data for specific features
curl "http://localhost:8000/api/evolution/projects/1?features=Login,Dashboard"
```

### Evolution Metrics Explained

#### Improvement Rate

Percentage of stories that improved in quality:

```
Improvement Rate = (Stories with positive score delta) / (Total stories with changes)
```

#### Regression Rate

Percentage of stories that declined in quality:

```
Regression Rate = (Stories with negative score delta) / (Total stories with changes)
```

#### Quality Volatility

Measure of how much quality scores fluctuate:

```
Quality Volatility = Standard deviation of score changes
```

- **Low volatility (< 0.5)**: Consistent quality
- **Medium volatility (0.5-1.0)**: Some fluctuation
- **High volatility (> 1.0)**: Highly variable quality

#### Trend Classification

Stories are classified into trend categories:

- **Improving**: Consistent upward trend in quality
- **Declining**: Consistent downward trend in quality
- **Stable**: Quality remains relatively constant
- **Volatile**: Quality fluctuates significantly
- **New**: Insufficient data for trend analysis

## Practical Use Cases

### 1. Quality Improvement Tracking

Monitor the effectiveness of quality improvement initiatives:

```bash
# Get most improved stories in the last month
curl "http://localhost:8000/api/evolution/projects/1/most-improved?days=30&limit=10"

# Response shows stories with highest positive score deltas
{
  "period": "30 days",
  "most_improved": [
    {
      "story_id": 123,
      "story_title": "User Login with Email",
      "improvement": 2,
      "from_score": 2,
      "to_score": 4,
      "improvement_date": "2024-11-01T16:45:00Z"
    }
  ]
}
```

### 2. Quality Regression Detection

Identify stories that need attention:

```bash
# Get most regressed stories
curl "http://localhost:8000/api/evolution/projects/1/most-regressed?days=30&limit=10"

# Get stories with recent regressions
curl "http://localhost:8000/api/evolution/projects/1?change_type=regression&days=7"
```

### 3. Team Performance Analysis

Analyze quality trends by team or feature:

```bash
# Get evolution metrics by feature
curl "http://localhost:8000/api/evolution/projects/1/by-feature"

# Response:
{
  "features": [
    {
      "feature_id": 10,
      "feature_name": "User Authentication",
      "stories_count": 8,
      "avg_improvement": 0.5,
      "improvement_rate": 0.75,
      "regression_rate": 0.125,
      "trend": "improving"
    },
    {
      "feature_id": 11,
      "feature_name": "Payment Processing",
      "stories_count": 12,
      "avg_improvement": -0.2,
      "improvement_rate": 0.25,
      "regression_rate": 0.42,
      "trend": "declining"
    }
  ]
}
```

### 4. Quality Forecasting

Predict future quality trends:

```bash
# Get quality trend predictions
curl "http://localhost:8000/api/evolution/projects/1/forecast?days=30"

# Response includes trend projections
{
  "forecast_period": "30 days",
  "current_avg_score": 3.2,
  "predicted_avg_score": 3.5,
  "confidence": 0.75,
  "trend_direction": "improving",
  "factors": [
    "Recent improvement initiatives",
    "Consistent analysis frequency",
    "Positive team engagement"
  ]
}
```

## Evolution Alerts and Notifications

### Automatic Quality Alerts

The system automatically generates alerts for significant quality changes:

#### Alert Types

1. **Significant Regression**: Story quality drops by 2+ points
2. **Mass Improvement**: Multiple stories improve simultaneously
3. **Quality Stagnation**: No quality changes for extended period
4. **Volatility Alert**: Quality fluctuates excessively

#### Viewing Alerts

```bash
# Get recent quality alerts
curl "http://localhost:8000/api/evolution/alerts?days=7"

# Response:
{
  "alerts": [
    {
      "alert_id": "qa_20241105_001",
      "type": "significant_regression",
      "severity": "high",
      "story_id": 456,
      "story_title": "Payment Gateway Integration",
      "details": {
        "from_score": 4,
        "to_score": 2,
        "score_delta": -2,
        "change_date": "2024-11-05T10:30:00Z",
        "change_reason": "content_changed"
      },
      "recommendations": [
        "Review recent changes to story content",
        "Check if acceptance criteria were modified",
        "Consider re-analyzing with updated context"
      ]
    }
  ]
}
```

### Custom Alert Configuration

Configure custom alerts based on your needs:

```bash
# Set up custom alert thresholds
curl -X POST http://localhost:8000/api/evolution/alerts/config \
  -H "Content-Type: application/json" \
  -d '{
    "project_id": 1,
    "thresholds": {
      "regression_threshold": 1.5,
      "improvement_threshold": 2.0,
      "stagnation_days": 14,
      "volatility_threshold": 1.2
    },
    "notification_channels": ["email", "webhook"]
  }'
```

## Best Practices

### 1. Regular Analysis Schedule

- Analyze stories weekly for active projects
- Re-analyze after significant content changes
- Schedule monthly comprehensive reviews

### 2. Meaningful Change Tracking

- Document reasons for story modifications
- Track changes to acceptance criteria separately
- Correlate quality changes with team activities

### 3. Trend Interpretation

- Look for patterns across multiple stories
- Consider external factors (team changes, training, etc.)
- Use longer time periods for stable trend analysis

### 4. Action-Oriented Analysis

- Focus on actionable insights
- Prioritize stories with negative trends
- Celebrate and learn from improvements

## Troubleshooting

### Common Issues

#### No Evolution Data Available

**Symptoms:**
- Empty evolution timelines
- "Insufficient data" messages
- Missing trend information

**Solutions:**
```bash
# Check if stories have multiple analyses
curl "http://localhost:8000/api/stories/123/analyses"

# Trigger reanalysis if needed
curl -X POST "http://localhost:8000/api/stories/123/analyze"

# Verify evolution tracking is enabled
curl "http://localhost:8000/health" | grep evolution
```

#### Inconsistent Trend Data

**Symptoms:**
- Conflicting trend classifications
- Unexpected score changes
- Missing change reasons

**Solutions:**
- Check for content hash changes
- Verify analysis timestamps
- Review change reason classifications

#### Performance Issues with Large Datasets

**Symptoms:**
- Slow evolution API responses
- Timeouts on large projects
- Memory issues during analysis

**Solutions:**
```bash
# Use pagination for large datasets
curl "http://localhost:8000/api/evolution/projects/1?limit=50&offset=0"

# Filter by date range to reduce scope
curl "http://localhost:8000/api/evolution/projects/1?days=30"

# Focus on specific features
curl "http://localhost:8000/api/evolution/projects/1?features=Login"
```

## Examples and Scenarios

### Example 1: Weekly Quality Review

```bash
#!/bin/bash
# Weekly quality review script

PROJECT_ID=1
DAYS=7

echo "=== Weekly Quality Review ==="
echo "Project: $PROJECT_ID"
echo "Period: Last $DAYS days"
echo

# Get overall evolution metrics
echo "Overall Metrics:"
curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID?days=$DAYS" | \
  jq '.summary | {improvement_rate, regression_rate, stories_with_changes}'

echo

# Get most improved stories
echo "Most Improved Stories:"
curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/most-improved?days=$DAYS&limit=5" | \
  jq '.most_improved[] | {story_title, improvement, from_score, to_score}'

echo

# Get stories needing attention
echo "Stories Needing Attention:"
curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/most-regressed?days=$DAYS&limit=5" | \
  jq '.most_regressed[] | {story_title, regression, from_score, to_score}'
```

### Example 2: Feature Quality Comparison

```bash
#!/bin/bash
# Compare quality evolution across features

PROJECT_ID=1

echo "=== Feature Quality Comparison ==="

# Get evolution by feature
curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/by-feature" | \
  jq '.features[] | {
    feature_name,
    stories_count,
    improvement_rate,
    regression_rate,
    trend
  }' | \
  jq -s 'sort_by(.improvement_rate) | reverse'
```

### Example 3: Quality Trend Analysis

```bash
#!/bin/bash
# Analyze quality trends over different time periods

PROJECT_ID=1

echo "=== Quality Trend Analysis ==="

for PERIOD in 7 30 90; do
  echo "Last $PERIOD days:"
  curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID?days=$PERIOD" | \
    jq '{
      period: .period.days,
      improvement_rate: .summary.improvement_rate,
      regression_rate: .summary.regression_rate,
      avg_score_change: .trends.avg_score_change,
      overall_trend: .trends.overall_trend
    }'
  echo
done
```

## API Reference Summary

### Project Evolution

- `GET /api/evolution/projects/{id}` - Get project evolution metrics
- `GET /api/evolution/projects/{id}/by-feature` - Evolution by feature
- `GET /api/evolution/projects/{id}/most-improved` - Most improved stories
- `GET /api/evolution/projects/{id}/most-regressed` - Most regressed stories
- `GET /api/evolution/projects/{id}/forecast` - Quality trend forecast

### Story Evolution

- `GET /api/evolution/stories/{id}/timeline` - Story evolution timeline
- `GET /api/evolution/stories/{id}/trend` - Story trend analysis
- `POST /api/evolution/stories/{id}/analyze` - Trigger reanalysis

### Evolution Alerts

- `GET /api/evolution/alerts` - Get quality alerts
- `POST /api/evolution/alerts/config` - Configure alert thresholds
- `GET /api/evolution/alerts/{id}` - Get specific alert details

### Query Parameters

Common query parameters across evolution endpoints:

- `days`: Number of days to analyze (default: 30)
- `from`: Start date (YYYY-MM-DD format)
- `to`: End date (YYYY-MM-DD format)
- `features`: Comma-separated feature names
- `change_type`: Filter by change type (improvement|regression|stable)
- `limit`: Maximum number of results
- `offset`: Number of results to skip

---

This guide provides comprehensive information for using Quality Evolution Analysis in ADO Analyzer V2. Use these insights to drive continuous improvement in your User Story quality and team performance.