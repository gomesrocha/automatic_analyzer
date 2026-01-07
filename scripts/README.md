# Database Migration Scripts

This directory contains scripts for managing database migrations in ADO Sync Analyzer V2.

## Files

- `migrate.py` - Main migration script with CLI interface
- `README.md` - This documentation file

## Quick Start

```bash
# Check migration status
python scripts/migrate.py status

# Run all pending migrations
python scripts/migrate.py migrate

# Validate database integrity
python scripts/migrate.py validate

# Create backup (SQLite only)
python scripts/migrate.py backup
```

## Available Commands

### migrate
Run all pending migrations in order.

```bash
python scripts/migrate.py migrate
```

### status
Show current migration status and history.

```bash
python scripts/migrate.py status
```

### validate
Validate database integrity and consistency.

```bash
python scripts/migrate.py validate
```

### backup
Create a backup of the current database (SQLite only).

```bash
python scripts/migrate.py backup
```

### rollback
Rollback a specific migration version.

```bash
python scripts/migrate.py rollback 005
```

### rollback-to
Rollback to a specific version (inclusive).

```bash
python scripts/migrate.py rollback-to 003
```

### help
Show usage information.

```bash
python scripts/migrate.py help
```

## Migration Versions

| Version | Name | Description |
|---------|------|-------------|
| 001 | Create initial tables | Creates base tables for clients, projects, epics, stories, analyses |
| 002 | Add performance indexes | Adds indexes for better query performance |
| 003 | Migrate Epic to Feature | Renames Epic to Feature, adds evolution tracking fields |
| 004 | Create reports table | Creates reports table for report generation system |
| 005 | Add reports indexes | Adds performance indexes for reports table |

## Safety Guidelines

1. **Always backup before migrations**:
   ```bash
   python scripts/migrate.py backup
   ```

2. **Test on development first**:
   - Never run untested migrations on production
   - Validate on a copy of production data

3. **Check status before and after**:
   ```bash
   python scripts/migrate.py status
   python scripts/migrate.py validate
   ```

4. **Have rollback plan ready**:
   - Know which migrations can be rolled back
   - Test rollback procedures in development

## Troubleshooting

### Migration Fails
1. Check the error message in the logs
2. Verify database permissions and disk space
3. Check if the database is locked by another process
4. Validate current database state

### Rollback Fails
1. Check if rollback is implemented for the migration
2. Some migrations may not be safely reversible
3. Manual cleanup may be required
4. Restore from backup if necessary

### Database Corruption
1. Stop the application immediately
2. Restore from the most recent backup
3. Re-run migrations from the backup point
4. Investigate the cause of corruption

## Production Deployment

### Pre-deployment Checklist
- [ ] Create production backup
- [ ] Test migrations on production copy
- [ ] Validate rollback procedures
- [ ] Plan maintenance window
- [ ] Prepare communication plan

### Deployment Steps
1. Put application in maintenance mode
2. Create backup: `python scripts/migrate.py backup`
3. Run migrations: `python scripts/migrate.py migrate`
4. Validate: `python scripts/migrate.py validate`
5. Test application functionality
6. Remove maintenance mode

### Post-deployment
1. Monitor application logs
2. Check database performance
3. Validate data consistency
4. Monitor resource usage

## Development

### Adding New Migrations

1. Create migration class in `app/infrastructure/persistence/migrations.py`:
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

2. Add to migration list:
   ```python
   self.migrations: List[Migration] = [
       # ... existing migrations
       MyNewMigrationV2(),
   ]
   ```

3. Test thoroughly:
   - Test forward migration
   - Test rollback
   - Validate data integrity

### Best Practices

1. **Always implement rollback** when possible
2. **Use transactions** for atomic operations
3. **Validate data** before and after migrations
4. **Create backups** before destructive operations
5. **Test on production copy** before deployment
6. **Document breaking changes**
7. **Keep migrations small** and focused
8. **Use descriptive names** and comments

## Support

For migration issues:
1. Check this documentation
2. Review migration logs
3. Validate database state with `python scripts/migrate.py validate`
4. Check the main documentation at `docs/migrations.md`
5. Contact the development team if needed

**Remember: Always backup before making changes!**