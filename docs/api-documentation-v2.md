# ADO Sync Analyzer V2 - API Documentation

## Overview

The ADO Sync Analyzer V2 provides a comprehensive REST API for managing Azure DevOps work item synchronization, quality analysis, and reporting. This API enables automated analysis of User Stories using local LLM models and provides detailed reporting capabilities.

## Base URL

```
http://localhost:8003
```

## Authentication

Currently, the API uses basic authentication. Future versions will support API keys and OAuth2.

## Core Concepts

### Hierarchy
- **Client** → **Project** → **Feature** → **Story** → **Analysis**
- Features replace the previous Epic concept for better ADO alignment
- Each Story can have multiple Analyses for evolution tracking

### Analysis Scoring
- **Overall Score**: 1-5 rating of story quality
- **SMART Analysis**: Specific, Measurable, Achievable, Relevant, Time-bound
- **Feasibility**: Technical complexity, resources, dependencies
- **Testability**: Test clarity, automation potential, coverage

## API Endpoints

### Health & System

#### GET /health
Get comprehensive system health status.

**Response:**
```json
{
  "status": "healthy",
  "timestamp": "2025-11-04T22:57:03.497Z",
  "version": "1.0.0",
  "checks": {
    "service": "running",
    "environment": "dev",
    "configuration": {
      "total_checks": 31,
      "passed": 26,
      "failed": 5,
      "success_rate": 83.9
    }
  }
}
```

#### GET /metrics
Prometheus-compatible metrics endpoint.

### Client Management

#### GET /clients/
List all clients.

#### POST /clients/
Create a new client.

**Request Body:**
```json
{
  "name": "Organization Name",
  "organization": "ado-org-name",
  "pat": "personal-access-token"
}
```

#### GET /clients/{client_id}
Get client details by ID.

#### PUT /clients/{client_id}
Update client information.

#### DELETE /clients/{client_id}
Delete a client.

### Synchronization

#### POST /manual-sync?client_id={id}
Manually trigger synchronization for a specific client.

**Response:**
```json
{
  "client_id": "1",
  "projects_discovered": 10,
  "stories_processed": 40,
  "stories_created": 35,
  "stories_updated": 5,
  "analyses_triggered": 38,
  "errors_count": 0,
  "duration_seconds": 45.2,
  "success_rate": 100.0
}
```

#### POST /sync/all
Synchronize all active clients.

### Data Queries

#### GET /projects?client_id={id}
List projects for a client.

**Response:**
```json
[
  {
    "id": 1,
    "client_id": 1,
    "ado_id": "a16cdb28-0dd2-4568-9103-887fca99ffcd",
    "name": "e-pat",
    "created_at": "2025-11-04T16:59:42.257639"
  }
]
```

#### GET /features?project_id={id}
List features for a project.

**Response:**
```json
[
  {
    "id": 1,
    "project_id": 1,
    "ado_id": "7086",
    "title": "Melhorias Pós Profisco",
    "state": "Active",
    "url": "https://dev.azure.com/...",
    "created_at": "2025-11-04T17:29:13.686966",
    "updated_at": "2025-11-04T17:29:13.686966"
  }
]
```

#### GET /stories?project_id={id}
List stories for a project with analysis scores.

**Query Parameters:**
- `project_id` (required): Project ID to filter stories

**Response:**
```json
[
  {
    "id": 2,
    "project_id": 1,
    "feature_id": 1,
    "ado_id": "614",
    "work_item_type": "Product Backlog Item",
    "title": "C4 - Não há acesso ao processo a partir da demanda",
    "description": "Story description...",
    "acceptance_criteria": "Given... When... Then...",
    "state": "Removed",
    "changed_date": "2024-09-26T15:17:58.157000",
    "rev": 7,
    "url": "https://dev.azure.com/...",
    "content_hash": "abc123...",
    "created_at": "2025-11-04T20:27:56.146244",
    "updated_at": "2025-11-04T20:27:56.146244",
    "analysis_overall": 3
  }
]
```

#### GET /stories/by-feature?feature_id={id}
List stories for a specific feature.

#### GET /stories/all?client_id={id}&limit={n}
List all stories for a client with pagination.

#### GET /stories/{story_id}
Get detailed story information.

### Analysis Data

#### GET /analyses?story_id={id}&limit={n}
List analyses for a story, ordered by creation date (newest first).

**Response:**
```json
[
  {
    "id": 1,
    "story_id": 2,
    "model_name": "local-llm",
    "created_at": "2025-11-04T20:27:56.182295",
    "overall_score": 3,
    "smart_json": {
      "specific": 4,
      "measurable": 5,
      "achievable": 4,
      "relevant": 5,
      "bound": 3
    },
    "feasibility": {
      "technical_complexity": 3,
      "resource_requirements": 4,
      "dependencies": 4,
      "risk_level": 2,
      "implementation_confidence": 4
    },
    "testability": {
      "test_clarity": 4,
      "automation_potential": 5,
      "coverage_completeness": 5,
      "verification_methods": 5,
      "quality_assurance": 5
    },
    "analysis_text": "Detailed analysis text..."
  }
]
```

#### GET /analyses/{analysis_id}
Get specific analysis by ID.

### Evolution Tracking

#### GET /evolution/projects/{project_id}
Get evolution metrics for a project.

**Query Parameters:**
- `date_from` (optional): Start date for analysis
- `date_to` (optional): End date for analysis
- `comparison_days` (optional): Number of days for comparison (default: 30)

**Response:**
```json
{
  "total_changes": 0,
  "improvements": 0,
  "regressions": 0,
  "stable": 0,
  "avg_score_change": 0.0,
  "most_improved_stories": [],
  "most_regressed_stories": [],
  "period_start": "2025-10-05T22:31:47.806975",
  "period_end": "2025-11-04T22:31:47.806975"
}
```

#### GET /evolution/stories/{story_id}/timeline
Get evolution timeline for a specific story.

**Response:**
```json
{
  "story_id": 2,
  "story_title": "C4 - Não há acesso ao processo a partir da demanda.",
  "first_analysis_at": "2025-11-04T20:27:56.146244",
  "last_analysis_at": "2025-11-04T20:27:56.146244",
  "analysis_count": 1,
  "current_score": 3,
  "previous_score": null,
  "score_delta": null,
  "trend": "new",
  "timeline": []
}
```

### Report Generation

#### POST /reports/projects/{project_id}/generate
Generate a project report.

**Request Body:**
```json
{
  "report_type": "html",
  "customization": {
    "title": "Custom Report Title",
    "description": "Report description",
    "include_evolution": true,
    "include_feature_breakdown": true,
    "group_by": "feature",
    "sort_by": "title"
  },
  "filters": {
    "date_from": "2025-01-01T00:00:00Z",
    "date_to": "2025-12-31T23:59:59Z",
    "min_score": 3,
    "max_score": 5,
    "feature_ids": [1, 2, 3],
    "include_unanalyzed": false
  }
}
```

**Note:** Currently experiencing greenlet issues. Use evolution and analysis endpoints for data access.

#### GET /reports/projects/{project_id}
List generated reports for a project.

### Reanalysis

#### POST /clients/reanalyze-stories
Trigger reanalysis of stories for a client.

**Request Body:**
```json
{
  "client_id": 1,
  "force_reanalysis": true,
  "limit": 100
}
```

## Error Handling

All endpoints return consistent error responses:

```json
{
  "code": "ERROR_CODE",
  "message": "Human readable error message"
}
```

### Common Error Codes

- `INVALID_CLIENT_ID`: Client ID format is invalid
- `CLIENT_NOT_FOUND`: Client does not exist
- `PROJECT_NOT_FOUND`: Project does not exist
- `STORY_NOT_FOUND`: Story does not exist
- `ANALYSIS_NOT_FOUND`: Analysis does not exist
- `SYNC_FAILED`: Synchronization process failed
- `INTERNAL_ERROR`: Internal server error

## Rate Limiting

- Default: 100 requests per minute per IP
- Sync operations: 10 requests per minute per client
- Report generation: 5 requests per minute per project

## Data Models

### Story Quality Metrics

Stories are analyzed across multiple dimensions:

1. **SMART Criteria** (1-5 scale each):
   - **Specific**: How clear and specific is the requirement?
   - **Measurable**: Can success be measured objectively?
   - **Achievable**: Is it realistic with available resources?
   - **Relevant**: Does it align with business goals?
   - **Time-bound**: Are there clear time constraints?

2. **Feasibility Analysis** (1-5 scale each):
   - **Technical Complexity**: How complex is the implementation?
   - **Resource Requirements**: What resources are needed?
   - **Dependencies**: How many dependencies exist?
   - **Risk Level**: What are the implementation risks?
   - **Implementation Confidence**: How confident are we in delivery?

3. **Testability Analysis** (1-5 scale each):
   - **Test Clarity**: How clear are the testing requirements?
   - **Automation Potential**: Can testing be automated?
   - **Coverage Completeness**: How complete are test scenarios?
   - **Verification Methods**: Are verification methods clear?
   - **Quality Assurance**: Is QA readiness adequate?

### Evolution Tracking

The system tracks quality changes over time:

- **Version**: Incremental version number for each analysis
- **Score Delta**: Change from previous analysis
- **Change Reason**: Why the analysis was triggered
- **Trend**: Overall quality trend (improving, declining, stable, new)

## Local LLM Integration

The system uses a local LLM model (llama-3.2-1b-instruct) for analysis:

- **Model Path**: `/app/gguf/llama-3.2-1b-instruct-q4_k_m.gguf`
- **Context Length**: 4096 tokens
- **Temperature**: 0.0 (deterministic)
- **Processing Time**: ~10-45 seconds per story

## Best Practices

### Synchronization
- Run manual sync during off-peak hours
- Monitor sync statistics for errors
- Use incremental sync for large datasets

### Analysis
- Allow sufficient time for LLM processing
- Monitor analysis quality trends
- Reanalyze stories after significant changes

### Reporting
- Use filters to focus on relevant data
- Cache reports for frequently accessed data
- Clean up old reports regularly

## Changelog

### V2.0.0 (Current)
- ✅ Local LLM integration (replaces Ollama)
- ✅ Feature-based hierarchy (replaces Epics)
- ✅ Evolution tracking with versioning
- ✅ Enhanced analysis with SMART/Feasibility/Testability
- ✅ Comprehensive API endpoints
- ⚠️ HTML report generation (greenlet issue pending)

### V1.0.0
- Basic ADO synchronization
- Ollama-based analysis
- Epic-based hierarchy
- Simple reporting