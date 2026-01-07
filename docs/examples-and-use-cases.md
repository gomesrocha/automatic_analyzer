# Examples and Use Cases - ADO Analyzer V2

## Overview

This document provides practical examples and real-world use cases for ADO Analyzer V2. Each example includes complete API calls, expected responses, and explanations of how to interpret and act on the results.

## Table of Contents

1. [Getting Started Examples](#getting-started-examples)
2. [Report Generation Use Cases](#report-generation-use-cases)
3. [Evolution Analysis Scenarios](#evolution-analysis-scenarios)
4. [Quality Improvement Workflows](#quality-improvement-workflows)
5. [Team Management Examples](#team-management-examples)
6. [Integration Examples](#integration-examples)
7. [Automation Scripts](#automation-scripts)

## Getting Started Examples

### Example 1: First-Time Setup

**Scenario**: Setting up ADO Analyzer V2 for a new project

#### Step 1: Create a Client

```bash
curl -X POST http://localhost:8000/clients \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Acme E-commerce",
    "organization": "acme-corp",
    "pat": "your-azure-devops-personal-access-token"
  }'
```

**Response:**
```json
{
  "id": 1,
  "name": "Acme E-commerce",
  "organization": "acme-corp",
  "created_at": "2024-11-05T10:00:00Z",
  "status": "active"
}
```

#### Step 2: Sync Data from Azure DevOps

```bash
curl -X POST http://localhost:8000/sync/clients/1
```

**Response:**
```json
{
  "client_id": 1,
  "projects_discovered": 3,
  "stories_processed": 127,
  "stories_created": 127,
  "stories_updated": 0,
  "analyses_triggered": 127,
  "duration_seconds": 45.2,
  "success_rate": 1.0
}
```

#### Step 3: Check Analysis Progress

```bash
curl "http://localhost:8000/stories?client_id=1&limit=5"
```

**Response:**
```json
{
  "stories": [
    {
      "id": 1,
      "title": "User Login with Email",
      "project_name": "E-commerce Platform",
      "feature_name": "User Authentication",
      "quality_score": 4,
      "analysis_status": "completed",
      "last_analyzed": "2024-11-05T10:15:00Z"
    }
  ],
  "total": 127,
  "analyzed": 127,
  "pending": 0
}
```

### Example 2: Health Check and Validation

**Scenario**: Verifying system health before important analysis

```bash
# Check overall system health
curl http://localhost:8000/health

# Check LLM status specifically
curl http://localhost:8000/health/llm

# Check performance monitoring
curl http://localhost:8000/health/llm/performance
```

**Expected Response (Healthy System):**
```json
{
  "status": "healthy",
  "model_info": {
    "model_loaded": true,
    "model_path": "./gguf/llama-3.2-1b-instruct-q4_k_m.gguf",
    "file_size_mb": 770.27
  },
  "performance": {
    "status": "healthy",
    "avg_inference_time_ms": 5200,
    "avg_memory_usage_mb": 1850.5,
    "recent_alerts": 0
  }
}
```

## Report Generation Use Cases

### Use Case 1: Sprint Planning Report

**Scenario**: Generate a report for upcoming sprint planning meeting

```bash
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Sprint 24 Planning Report",
    "description": "Quality analysis for stories planned for Sprint 24",
    "template": "detailed_analysis",
    "filters": {
      "story_states": ["New", "Approved", "Committed"],
      "min_quality_score": 2,
      "include_evolution": true,
      "group_by_feature": true
    }
  }'
```

**Use the report to:**
- Identify stories that need quality improvement before sprint start
- Prioritize high-quality stories for sprint inclusion
- Plan quality improvement activities during sprint

### Use Case 2: Executive Quality Dashboard

**Scenario**: Monthly executive report showing quality trends

```bash
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Executive Quality Dashboard - November 2024",
    "description": "High-level quality metrics and trends for executive review",
    "template": "executive_summary",
    "filters": {
      "date_from": "2024-10-01",
      "date_to": "2024-10-31",
      "include_evolution": true,
      "evolution_period_days": 90
    }
  }'
```

**Report includes:**
- Overall quality score trends
- Improvement/regression rates
- Feature-level quality comparison
- Recommendations for quality initiatives

### Use Case 3: Feature Team Report

**Scenario**: Weekly report for a specific feature team

```bash
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Authentication Team - Week 45 Report",
    "description": "Quality analysis for authentication-related features",
    "template": "detailed_analysis",
    "filters": {
      "features": ["User Login", "Password Reset", "Two-Factor Auth", "OAuth Integration"],
      "date_from": "2024-11-04",
      "date_to": "2024-11-10",
      "include_recommendations": true,
      "group_by_feature": true
    }
  }'
```

**Team uses report to:**
- Review quality of current work
- Identify improvement opportunities
- Plan quality-focused activities
- Track progress against quality goals

## Evolution Analysis Scenarios

### Scenario 1: Quality Regression Investigation

**Problem**: Quality scores have dropped for several stories in the payment feature

#### Step 1: Identify Affected Stories

```bash
curl "http://localhost:8000/api/evolution/projects/1/most-regressed?days=7&limit=10"
```

**Response:**
```json
{
  "most_regressed": [
    {
      "story_id": 456,
      "story_title": "Payment Gateway Integration",
      "regression": -2,
      "from_score": 4,
      "to_score": 2,
      "change_date": "2024-11-03T14:30:00Z",
      "change_reason": "content_changed"
    },
    {
      "story_id": 457,
      "story_title": "Credit Card Validation",
      "regression": -1,
      "from_score": 3,
      "to_score": 2,
      "change_date": "2024-11-03T15:15:00Z",
      "change_reason": "content_changed"
    }
  ]
}
```

#### Step 2: Analyze Evolution Timeline

```bash
curl http://localhost:8000/api/evolution/stories/456/timeline
```

**Response shows:**
- Story was modified on 2024-11-03
- Quality dropped from 4 to 2
- Change reason: content_changed

#### Step 3: Investigation Actions

1. **Review Recent Changes**: Check what content was modified
2. **Compare Versions**: Look at before/after story content
3. **Team Discussion**: Understand why changes were made
4. **Quality Recovery**: Plan improvements to restore quality

### Scenario 2: Success Story Analysis

**Goal**: Understand what led to significant quality improvements

#### Step 1: Find Most Improved Stories

```bash
curl "http://localhost:8000/api/evolution/projects/1/most-improved?days=30&limit=5"
```

**Response:**
```json
{
  "most_improved": [
    {
      "story_id": 123,
      "story_title": "User Profile Management",
      "improvement": 3,
      "from_score": 2,
      "to_score": 5,
      "improvement_date": "2024-10-25T11:00:00Z"
    }
  ]
}
```

#### Step 2: Analyze Improvement Pattern

```bash
curl http://localhost:8000/api/evolution/stories/123/timeline
```

**Timeline shows:**
- Initial score: 2 (poor acceptance criteria)
- Improvement 1: Score 3 (added specific requirements)
- Improvement 2: Score 5 (added comprehensive test scenarios)

#### Step 3: Extract Best Practices

Document what worked:
- Added specific, measurable acceptance criteria
- Included edge cases and error scenarios
- Clarified business value and user context
- Improved testability with clear verification steps

### Scenario 3: Team Performance Comparison

**Goal**: Compare quality performance across different teams

```bash
curl "http://localhost:8000/api/evolution/projects/1/by-feature"
```

**Response:**
```json
{
  "features": [
    {
      "feature_name": "User Authentication",
      "team": "Team Alpha",
      "stories_count": 15,
      "avg_quality_score": 4.2,
      "improvement_rate": 0.67,
      "regression_rate": 0.13,
      "trend": "improving"
    },
    {
      "feature_name": "Payment Processing",
      "team": "Team Beta",
      "stories_count": 12,
      "avg_quality_score": 3.1,
      "improvement_rate": 0.25,
      "regression_rate": 0.42,
      "trend": "declining"
    }
  ]
}
```

**Analysis:**
- Team Alpha: High performance, consistent improvement
- Team Beta: Needs support, declining trend

**Actions:**
- Share Team Alpha's best practices with Team Beta
- Provide additional training for Team Beta
- Implement peer review process

## Quality Improvement Workflows

### Workflow 1: Story Quality Gate Process

**Goal**: Implement quality gates in development workflow

#### Quality Gate Implementation

```bash
#!/bin/bash
# Quality gate script for CI/CD pipeline

STORY_ID=$1
MIN_QUALITY_SCORE=3

# Get current quality score
SCORE=$(curl -s "http://localhost:8000/stories/$STORY_ID" | jq '.quality_score')

if [ "$SCORE" -lt "$MIN_QUALITY_SCORE" ]; then
    echo "❌ Quality gate failed: Score $SCORE < $MIN_QUALITY_SCORE"
    echo "Story needs quality improvement before development"
    exit 1
else
    echo "✅ Quality gate passed: Score $SCORE >= $MIN_QUALITY_SCORE"
    exit 0
fi
```

#### Integration with Azure DevOps

```yaml
# Azure DevOps Pipeline
trigger:
  branches:
    include:
    - main
    - feature/*

stages:
- stage: QualityGate
  jobs:
  - job: StoryQualityCheck
    steps:
    - script: |
        # Extract story ID from branch name or commit message
        STORY_ID=$(echo $(Build.SourceBranch) | grep -o '[0-9]\+')
        ./scripts/quality-gate.sh $STORY_ID
      displayName: 'Check Story Quality'
```

### Workflow 2: Continuous Quality Monitoring

**Goal**: Monitor quality trends and alert on issues

#### Daily Quality Check Script

```bash
#!/bin/bash
# Daily quality monitoring script

PROJECT_ID=1
ALERT_THRESHOLD=-1.0  # Alert if average change is negative

# Get yesterday's quality changes
YESTERDAY=$(date -d "yesterday" +%Y-%m-%d)
TODAY=$(date +%Y-%m-%d)

EVOLUTION_DATA=$(curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID?from=$YESTERDAY&to=$TODAY")

AVG_CHANGE=$(echo $EVOLUTION_DATA | jq '.trends.avg_score_change')
REGRESSION_RATE=$(echo $EVOLUTION_DATA | jq '.summary.regression_rate')

# Check for concerning trends
if (( $(echo "$AVG_CHANGE < $ALERT_THRESHOLD" | bc -l) )); then
    echo "🚨 ALERT: Quality declining (avg change: $AVG_CHANGE)"
    
    # Get most regressed stories
    REGRESSED_STORIES=$(curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/most-regressed?days=1")
    
    echo "Stories needing attention:"
    echo $REGRESSED_STORIES | jq '.most_regressed[] | "\(.story_title): \(.from_score) → \(.to_score)"'
    
    # Send alert (integrate with your notification system)
    # send_slack_alert "Quality Alert" "$REGRESSED_STORIES"
fi
```

### Workflow 3: Quality Improvement Sprint

**Goal**: Dedicated sprint for improving story quality

#### Sprint Planning

```bash
# Identify stories needing improvement
curl "http://localhost:8000/stories?project_id=1&max_quality_score=2" | \
  jq '.stories[] | {id, title, quality_score, feature_name}' | \
  jq -s 'sort_by(.quality_score)'
```

#### Progress Tracking

```bash
#!/bin/bash
# Track improvement sprint progress

PROJECT_ID=1
SPRINT_START="2024-11-04"

echo "=== Quality Improvement Sprint Progress ==="

# Stories improved during sprint
IMPROVED=$(curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/most-improved?from=$SPRINT_START" | \
  jq '.most_improved | length')

# Stories still needing work
LOW_QUALITY=$(curl -s "http://localhost:8000/stories?project_id=$PROJECT_ID&max_quality_score=2" | \
  jq '.total')

echo "Stories improved: $IMPROVED"
echo "Stories still needing work: $LOW_QUALITY"

# Calculate improvement rate
TOTAL_STORIES=$(curl -s "http://localhost:8000/stories?project_id=$PROJECT_ID" | jq '.total')
IMPROVEMENT_RATE=$(echo "scale=2; $IMPROVED / $TOTAL_STORIES * 100" | bc)

echo "Sprint improvement rate: $IMPROVEMENT_RATE%"
```

## Team Management Examples

### Example 1: Onboarding New Team Members

**Scenario**: Help new team members understand quality standards

#### Create Training Report

```bash
curl -X POST http://localhost:8000/api/reports/projects/1/generate \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Quality Standards Training Report",
    "description": "Examples of high and low quality stories for training",
    "template": "detailed_analysis",
    "filters": {
      "include_examples": true,
      "quality_range": [1, 5],
      "max_stories_per_score": 3
    }
  }'
```

#### Training Checklist

```bash
#!/bin/bash
# New team member quality training checklist

echo "=== Quality Training Checklist ==="
echo "□ Review quality standards documentation"
echo "□ Analyze training report examples"
echo "□ Practice writing user stories"
echo "□ Get stories analyzed and reviewed"
echo "□ Participate in quality review session"

# Generate practice stories for analysis
curl -X POST http://localhost:8000/api/training/practice-stories \
  -H "Content-Type: application/json" \
  -d '{
    "trainee": "new-team-member",
    "difficulty": "beginner",
    "count": 5
  }'
```

### Example 2: Team Performance Review

**Scenario**: Quarterly team performance assessment

```bash
#!/bin/bash
# Quarterly team performance review

PROJECT_ID=1
QUARTER_START="2024-10-01"
QUARTER_END="2024-12-31"

echo "=== Q4 Team Performance Review ==="

# Overall team metrics
TEAM_METRICS=$(curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID?from=$QUARTER_START&to=$QUARTER_END")

echo "Team Quality Metrics:"
echo $TEAM_METRICS | jq '{
  avg_quality_score: .summary.avg_quality_score,
  improvement_rate: .summary.improvement_rate,
  regression_rate: .summary.regression_rate,
  stories_analyzed: .summary.analyzed_stories
}'

# Feature team comparison
echo -e "\nFeature Team Performance:"
curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/by-feature?from=$QUARTER_START&to=$QUARTER_END" | \
  jq '.features[] | {
    feature: .feature_name,
    avg_score: .avg_quality_score,
    improvement_rate: .improvement_rate,
    trend: .trend
  }' | \
  jq -s 'sort_by(.avg_score) | reverse'

# Top performers
echo -e "\nTop Quality Improvements:"
curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/most-improved?from=$QUARTER_START&limit=5" | \
  jq '.most_improved[] | "\(.story_title): +\(.improvement) points"'
```

## Integration Examples

### Example 1: Slack Integration

**Scenario**: Send quality alerts to Slack channel

```bash
#!/bin/bash
# Slack integration for quality alerts

SLACK_WEBHOOK="https://hooks.slack.com/services/YOUR/SLACK/WEBHOOK"
PROJECT_ID=1

# Check for quality regressions
REGRESSIONS=$(curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/most-regressed?days=1")
REGRESSION_COUNT=$(echo $REGRESSIONS | jq '.most_regressed | length')

if [ "$REGRESSION_COUNT" -gt 0 ]; then
    # Format Slack message
    MESSAGE=$(cat <<EOF
{
  "text": "🚨 Quality Alert: $REGRESSION_COUNT stories regressed",
  "attachments": [
    {
      "color": "danger",
      "fields": [
        {
          "title": "Stories Needing Attention",
          "value": "$(echo $REGRESSIONS | jq -r '.most_regressed[] | "• \(.story_title): \(.from_score) → \(.to_score)"' | head -5 | tr '\n' '\\n')",
          "short": false
        }
      ],
      "actions": [
        {
          "type": "button",
          "text": "View Full Report",
          "url": "http://localhost:8000/reports/projects/$PROJECT_ID"
        }
      ]
    }
  ]
}
EOF
)

    # Send to Slack
    curl -X POST -H 'Content-type: application/json' \
         --data "$MESSAGE" \
         $SLACK_WEBHOOK
fi
```

### Example 2: Jira Integration

**Scenario**: Update Jira tickets with quality scores

```bash
#!/bin/bash
# Jira integration script

JIRA_URL="https://your-company.atlassian.net"
JIRA_USER="your-email@company.com"
JIRA_TOKEN="your-jira-api-token"
PROJECT_ID=1

# Get stories with Jira ticket references
STORIES=$(curl -s "http://localhost:8000/stories?project_id=$PROJECT_ID&has_jira_ref=true")

echo $STORIES | jq -c '.stories[]' | while read story; do
    STORY_ID=$(echo $story | jq -r '.id')
    JIRA_KEY=$(echo $story | jq -r '.jira_key')
    QUALITY_SCORE=$(echo $story | jq -r '.quality_score')
    
    # Update Jira ticket with quality score
    curl -X PUT \
         -H "Content-Type: application/json" \
         -u "$JIRA_USER:$JIRA_TOKEN" \
         --data "{
           \"fields\": {
             \"customfield_10001\": $QUALITY_SCORE
           }
         }" \
         "$JIRA_URL/rest/api/3/issue/$JIRA_KEY"
    
    echo "Updated $JIRA_KEY with quality score $QUALITY_SCORE"
done
```

### Example 3: GitHub Actions Integration

**Scenario**: Quality check in GitHub Actions workflow

```yaml
# .github/workflows/quality-check.yml
name: Story Quality Check

on:
  pull_request:
    types: [opened, synchronize]

jobs:
  quality-check:
    runs-on: ubuntu-latest
    steps:
    - name: Extract Story ID
      id: story-id
      run: |
        # Extract story ID from PR title or branch name
        STORY_ID=$(echo "${{ github.head_ref }}" | grep -o '[0-9]\+' | head -1)
        echo "story_id=$STORY_ID" >> $GITHUB_OUTPUT
    
    - name: Check Story Quality
      id: quality-check
      run: |
        STORY_ID="${{ steps.story-id.outputs.story_id }}"
        if [ -n "$STORY_ID" ]; then
          QUALITY_DATA=$(curl -s "http://ado-analyzer:8000/stories/$STORY_ID")
          QUALITY_SCORE=$(echo $QUALITY_DATA | jq '.quality_score')
          echo "quality_score=$QUALITY_SCORE" >> $GITHUB_OUTPUT
          
          if [ "$QUALITY_SCORE" -lt 3 ]; then
            echo "quality_passed=false" >> $GITHUB_OUTPUT
          else
            echo "quality_passed=true" >> $GITHUB_OUTPUT
          fi
        fi
    
    - name: Comment on PR
      uses: actions/github-script@v6
      with:
        script: |
          const qualityScore = '${{ steps.quality-check.outputs.quality_score }}';
          const qualityPassed = '${{ steps.quality-check.outputs.quality_passed }}';
          
          if (qualityScore) {
            const emoji = qualityPassed === 'true' ? '✅' : '❌';
            const status = qualityPassed === 'true' ? 'PASSED' : 'FAILED';
            
            github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: `${emoji} **Story Quality Check ${status}**\n\nQuality Score: ${qualityScore}/5\n\n${qualityPassed === 'false' ? 'Please improve story quality before merging.' : 'Story meets quality standards!'}`
            });
          }
    
    - name: Fail if Quality Too Low
      if: steps.quality-check.outputs.quality_passed == 'false'
      run: |
        echo "Story quality score is too low. Please improve the story before merging."
        exit 1
```

## Automation Scripts

### Script 1: Daily Quality Report

```bash
#!/bin/bash
# daily-quality-report.sh
# Run daily to generate and distribute quality reports

PROJECT_ID=1
REPORT_DATE=$(date +%Y-%m-%d)
RECIPIENTS="team-lead@company.com product-owner@company.com"

echo "Generating daily quality report for $REPORT_DATE..."

# Generate report
REPORT_RESPONSE=$(curl -X POST http://localhost:8000/api/reports/projects/$PROJECT_ID/generate \
  -H "Content-Type: application/json" \
  -d "{
    \"title\": \"Daily Quality Report - $REPORT_DATE\",
    \"description\": \"Daily quality metrics and trends\",
    \"template\": \"daily_summary\",
    \"filters\": {
      \"date_from\": \"$REPORT_DATE\",
      \"date_to\": \"$REPORT_DATE\",
      \"include_evolution\": true
    }
  }")

REPORT_ID=$(echo $REPORT_RESPONSE | jq -r '.report_id')

# Wait for report completion
echo "Waiting for report generation..."
while true; do
    STATUS=$(curl -s "http://localhost:8000/api/reports/projects/$PROJECT_ID" | \
             jq -r ".reports[] | select(.report_id == \"$REPORT_ID\") | .status")
    
    if [ "$STATUS" = "completed" ]; then
        break
    elif [ "$STATUS" = "failed" ]; then
        echo "Report generation failed"
        exit 1
    fi
    
    sleep 10
done

# Download and email report
REPORT_URL="http://localhost:8000/api/reports/projects/$PROJECT_ID/html/$REPORT_ID"
curl -s "$REPORT_URL" > "daily-report-$REPORT_DATE.html"

# Send email (requires mail command configured)
echo "Daily quality report attached" | \
  mail -s "Daily Quality Report - $REPORT_DATE" \
       -a "daily-report-$REPORT_DATE.html" \
       $RECIPIENTS

echo "Daily quality report sent to: $RECIPIENTS"
```

### Script 2: Quality Trend Analysis

```bash
#!/bin/bash
# quality-trend-analysis.sh
# Analyze quality trends over different time periods

PROJECT_ID=1

echo "=== Quality Trend Analysis ==="
echo "Generated: $(date)"
echo

# Function to get metrics for a period
get_metrics() {
    local days=$1
    local label=$2
    
    echo "=== $label ==="
    curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID?days=$days" | \
      jq '{
        period: .period.days,
        total_stories: .summary.total_stories,
        analyzed_stories: .summary.analyzed_stories,
        improvement_rate: .summary.improvement_rate,
        regression_rate: .summary.regression_rate,
        avg_score_change: .trends.avg_score_change,
        overall_trend: .trends.overall_trend
      }'
    echo
}

# Analyze different time periods
get_metrics 7 "Last 7 Days"
get_metrics 30 "Last 30 Days"
get_metrics 90 "Last 90 Days"

# Get top performers
echo "=== Top Improved Stories (Last 30 Days) ==="
curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/most-improved?days=30&limit=5" | \
  jq '.most_improved[] | "\(.story_title): +\(.improvement) points (\(.from_score) → \(.to_score))"'

echo
echo "=== Stories Needing Attention ==="
curl -s "http://localhost:8000/api/evolution/projects/$PROJECT_ID/most-regressed?days=30&limit=5" | \
  jq '.most_regressed[] | "\(.story_title): \(.regression) points (\(.from_score) → \(.to_score))"'
```

### Script 3: Automated Quality Gates

```bash
#!/bin/bash
# quality-gates.sh
# Implement quality gates for different stages

PROJECT_ID=1
MIN_SCORE_DEVELOPMENT=3
MIN_SCORE_PRODUCTION=4

# Function to check quality gate
check_quality_gate() {
    local story_id=$1
    local min_score=$2
    local gate_name=$3
    
    STORY_DATA=$(curl -s "http://localhost:8000/stories/$story_id")
    CURRENT_SCORE=$(echo $STORY_DATA | jq '.quality_score')
    STORY_TITLE=$(echo $STORY_DATA | jq -r '.title')
    
    if [ "$CURRENT_SCORE" -ge "$min_score" ]; then
        echo "✅ $gate_name PASSED: '$STORY_TITLE' (Score: $CURRENT_SCORE/$min_score)"
        return 0
    else
        echo "❌ $gate_name FAILED: '$STORY_TITLE' (Score: $CURRENT_SCORE/$min_score)"
        
        # Get improvement suggestions
        SUGGESTIONS=$(curl -s "http://localhost:8000/api/stories/$story_id/suggestions")
        echo "   Suggestions:"
        echo $SUGGESTIONS | jq -r '.suggestions[]' | sed 's/^/   - /'
        
        return 1
    fi
}

# Example usage
STORY_ID=${1:-""}
GATE_TYPE=${2:-"development"}

if [ -z "$STORY_ID" ]; then
    echo "Usage: $0 <story_id> [development|production]"
    exit 1
fi

case $GATE_TYPE in
    "development")
        check_quality_gate $STORY_ID $MIN_SCORE_DEVELOPMENT "Development Gate"
        ;;
    "production")
        check_quality_gate $STORY_ID $MIN_SCORE_PRODUCTION "Production Gate"
        ;;
    *)
        echo "Invalid gate type. Use 'development' or 'production'"
        exit 1
        ;;
esac
```

## Conclusion

These examples and use cases demonstrate the versatility and power of ADO Analyzer V2. Use them as starting points for your own implementations, adapting them to your specific needs and workflows.

Key takeaways:
- **Start Simple**: Begin with basic reports and gradually add complexity
- **Automate Routine Tasks**: Use scripts for daily/weekly quality checks
- **Integrate with Existing Tools**: Connect with Slack, Jira, GitHub, etc.
- **Focus on Actionable Insights**: Use data to drive quality improvements
- **Build Quality Culture**: Make quality visible and celebrated

For more examples and community contributions, check the project documentation and community forums.