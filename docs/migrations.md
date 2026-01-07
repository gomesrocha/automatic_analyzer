# Database Migrations Guide

This document describes the database migration system for ADO Sync Analyzer V2.

## Overview

The migration system provides:
- **Forward migrations**: Apply schema changes and data transformations
- **Rollback support**: Undo migrations when needed
- **Data integrity validation**: Ensure database consistency
- **Backup capabilities**: Create backups before major changes

## Migration Versions

### Version 001: Create Initial Tables
- **Purpose**: Create base tables for clients, projects, epics, stories, and analyses
- **Tables**: `clients`, `projects`, `epics`, `stories`, `analyses`
- **Rollback**: Not recommended (would destroy all data)

### Version 002: Add Performance Indexes
- **Purpose**: Add indexes for better query performance
- **Changes**: Indexes on frequently queried columns
- **Rollback**: Drops all performance indexes

### Version 003: Migrate Epic to Feature
- **Purpose**: Rename Epic to Feature and add evolution tracking
- **Changes**:
  - Creates `features` table
  - Migrates data from `epics` to `features`
  - Adds `feature_id` column to `stories`
  - Adds evolution tracking fields to `stories` and `analyses`
  - Updates existing data with analysis tracking information
- **Rollback**: Restores epic_id references and removes new columns

### Version 004: Create Reports Table
- **Purpose**: Add report generation system
- **Changes**:
  - Creates `reports` table with proper constraints
  - Supports HTML, JSON, PDF, and CSV report types
  - Includes status tracking and expiration
- **Rollback**: Drops reports table

### Version 005: Add Reports Indexes
- **Purpose**: Optimize report queries
- **Changes**: Adds performance indexes for reports table
- **Rollback**: Drops all reports-related indexes

## Usage

### Running Migrations

```bash
# Run all pending migrations
python scripts/migrate.py migrate

# Check migration status
python scripts/migrate.py status

# Validate database integrity
python scripts/migrate.py validate
```

### Rollback Operations

```bash
# Rollback specific migration
python scripts/migrate.py rollback 005

# Rollback to specific version (rolls back everything after)
python scripts/migrate.py rollback-to 003
```

### Backup and Recovery

```bash
# Create backup before major changes
python scripts/migrate.py backup

# The backup will be created with timestamp
# Example: ado_analyzer_backup_20241103_150230.db
```

## Migration Safety

### Before Running Migrations

1. **Create a backup**:
   ```bash
   python scripts/migrate.py backup
   ```

2. **Check current status**:
   ```bash
   python scripts/migrate.py status
   ```

3. **Validate current database**:
   ```bash
   python scripts/migrate.py validate
   ```

### After Running Migrations

1. **Validate integrity**:
   ```bash
   python scripts/migrate.py validate
   ```

2. **Check application functionality**:
   - Test API endpoints
   - Verify data consistency
   - Check report generation

## Rollback Procedures

### Emergency Rollback

If a migration causes issues:

1. **Stop the application**
2. **Rollback the problematic migration**:
   ```bash
   python scripts/migrate.py rollback <version>
   ```
3. **Validate database**:
   ```bash
   python scripts/migrate.py validate
   ```
4. **Restart application**

### Planned Rollback

For planned rollbacks to a specific version:

1. **Create backup**:
   ```bash
   python scripts/migrate.py backup
   ```
2. **Rollback to target version**:
   ```bash
   python scripts/migrate.py rollback-to <target_version>
   ```
3. **Validate database**:
   ```bash
   python scripts/migrate.py validate
   ```

## Data Integrity Checks

The validation system checks:

- **Table existence**: All required tables are present
- **Foreign key constraints**: No orphaned records
- **Data consistency**: Relationships are maintained
- **Evolution tracking**: Analysis tracking data is complete

### Common Issues and Solutions

#### Orphaned Records
```sql
-- Find orphaned stories (feature_id references non-existent feature)
SELECT COUNT(*) FROM stories s 
WHERE s.feature_id IS NOT NULL 
AND NOT EXISTS (SELECT 1 FROM features f WHERE f.id = s.feature_id);

-- Fix: Update feature_id to NULL or create missing features
UPDATE stories SET feature_id = NULL WHERE feature_id NOT IN (SELECT id FROM features);
```

#### Missing Evolution Data
```sql
-- Update missing analysis tracking for stories
UPDATE stories 
SET first_analysis_at = (SELECT MIN(created_at) FROM analyses WHERE story_id = stories.id),
    last_analysis_at = (SELECT MAX(created_at) FROM analyses WHERE story_id = stories.id),
    analysis_count = (SELECT COUNT(*) FROM analyses WHERE story_id = stories.id)
WHERE EXISTS (SELECT 1 FROM analyses WHERE story_id = stories.id);
```

## Development Guidelines

### Adding New Migrations

1. **Create migration class**:
   ```python
   class MyNewMigrationV2(Migration):
       def __init__(self):
           super().__init__("006", "My new migration")
       
       async def apply(self, session: AsyncSession):
           # Implementation
           pass
       
       async def rollback(self, session: AsyncSession):
           # Rollback implementation
           pass
   ```

2. **Add to migration list**:
   ```python
   self.migrations: List[Migration] = [
       # ... existing migrations
       MyNewMigrationV2(),
   ]
   ```

3. **Test thoroughly**:
   - Test forward migration
   - Test rollback
   - Validate data integrity

### Migration Best Practices

1. **Always implement rollback** when possible
2. **Use transactions** for atomic operations
3. **Validate data** before and after migrations
4. **Create backups** before destructive operations
5. **Test on copy of production data**
6. **Document breaking changes**

## Troubleshooting

### Migration Fails

1. Check logs for specific error
2. Verify database permissions
3. Check disk space
4. Validate current schema state

### Rollback Fails

1. Check if rollback is implemented
2. Verify database state
3. Manual cleanup may be required
4. Restore from backup if necessary

### Performance Issues

1. Check if indexes are created
2. Analyze query performance
3. Consider adding specific indexes
4. Monitor resource usage during migration

## Production Deployment

### Pre-deployment Checklist

- [ ] Backup production database
- [ ] Test migrations on production copy
- [ ] Validate rollback procedures
- [ ] Plan maintenance window
- [ ] Prepare rollback plan

### Deployment Steps

1. **Maintenance mode**: Put application in maintenance mode
2. **Backup**: Create production backup
3. **Migrate**: Run migrations
4. **Validate**: Check database integrity
5. **Test**: Verify application functionality
6. **Go live**: Remove maintenance mode

### Post-deployment

1. Monitor application performance
2. Check error logs
3. Validate data consistency
4. Monitor resource usage

## Support

For migration issues:
1. Check this documentation
2. Review migration logs
3. Validate database state
4. Contact development team if needed

Remember: **Always backup before making changes!**