"""Add sync history tracking table.

Revision ID: add_sync_history_table
Revises: add_invest_fields
Create Date: 2024-01-15 10:30:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

# revision identifiers
revision = 'add_sync_history_table'
down_revision = 'add_invest_fields'
branch_labels = None
depends_on = None


def upgrade():
    """Create sync history tracking table."""
    
    # Create sync_history table
    op.create_table(
        'sync_history',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column('project_id', sa.Integer(), sa.ForeignKey('projects.id'), nullable=False),
        sa.Column('sync_type', sa.String(20), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        
        # Sync statistics
        sa.Column('items_checked', sa.Integer(), default=0, nullable=False),
        sa.Column('items_changed', sa.Integer(), default=0, nullable=False),
        sa.Column('items_processed', sa.Integer(), default=0, nullable=False),
        sa.Column('errors_count', sa.Integer(), default=0, nullable=False),
        
        # Status tracking
        sa.Column('status', sa.String(20), default='running', nullable=False),
        sa.Column('error_message', sa.Text(), nullable=True),
        
        # Last successful sync timestamp for incremental sync
        sa.Column('last_successful_sync', sa.DateTime(timezone=True), nullable=True),
        
        # Metadata
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False)
    )
    
    # Create indexes for performance
    op.create_index('idx_sync_history_project_id', 'sync_history', ['project_id'])
    op.create_index('idx_sync_history_status', 'sync_history', ['status'])
    op.create_index('idx_sync_history_sync_type', 'sync_history', ['sync_type'])
    op.create_index('idx_sync_history_started_at', 'sync_history', ['started_at'])
    
    # Create composite index for finding last successful sync
    op.create_index(
        'idx_sync_history_project_success', 
        'sync_history', 
        ['project_id', 'status', 'completed_at']
    )
    
    # Add check constraints
    op.create_check_constraint(
        'ck_sync_history_sync_type',
        'sync_history',
        "sync_type IN ('full', 'incremental')"
    )
    
    op.create_check_constraint(
        'ck_sync_history_status',
        'sync_history',
        "status IN ('running', 'completed', 'failed', 'cancelled')"
    )
    
    op.create_check_constraint(
        'ck_sync_history_items_non_negative',
        'sync_history',
        'items_checked >= 0 AND items_changed >= 0 AND items_processed >= 0 AND errors_count >= 0'
    )


def downgrade():
    """Drop sync history tracking table."""
    
    # Drop check constraints
    op.drop_constraint('ck_sync_history_items_non_negative', 'sync_history', type_='check')
    op.drop_constraint('ck_sync_history_status', 'sync_history', type_='check')
    op.drop_constraint('ck_sync_history_sync_type', 'sync_history', type_='check')
    
    # Drop indexes
    op.drop_index('idx_sync_history_project_success', table_name='sync_history')
    op.drop_index('idx_sync_history_started_at', table_name='sync_history')
    op.drop_index('idx_sync_history_sync_type', table_name='sync_history')
    op.drop_index('idx_sync_history_status', table_name='sync_history')
    op.drop_index('idx_sync_history_project_id', table_name='sync_history')
    
    # Drop table
    op.drop_table('sync_history')