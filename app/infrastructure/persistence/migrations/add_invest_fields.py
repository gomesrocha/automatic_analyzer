"""Add INVEST fields to analyses table.

Revision ID: add_invest_fields
Revises: add_nfr_and_test_tables
Create Date: 2024-01-15 10:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import text

# revision identifiers
revision = 'add_invest_fields'
down_revision = 'add_nfr_and_test_tables'
branch_labels = None
depends_on = None


def upgrade():
    """Add INVEST fields to analyses table."""
    
    # Add INVEST score columns
    op.add_column('analyses', sa.Column('independent_score', sa.Integer(), nullable=True))
    op.add_column('analyses', sa.Column('negotiable_score', sa.Integer(), nullable=True))
    op.add_column('analyses', sa.Column('valuable_score', sa.Integer(), nullable=True))
    op.add_column('analyses', sa.Column('estimable_score', sa.Integer(), nullable=True))
    op.add_column('analyses', sa.Column('small_score', sa.Integer(), nullable=True))
    op.add_column('analyses', sa.Column('testable_score', sa.Integer(), nullable=True))
    
    # Add acceptance criteria tracking
    op.add_column('analyses', sa.Column('has_acceptance_criteria', sa.Boolean(), nullable=False, server_default='true'))
    op.add_column('analyses', sa.Column('penalty_reason', sa.String(100), nullable=True))
    
    # Add INVEST analysis text
    op.add_column('analyses', sa.Column('invest_analysis_text', sa.Text(), nullable=True))
    
    # Create indexes for performance
    op.create_index('idx_analyses_invest_scores', 'analyses', ['testable_score', 'has_acceptance_criteria'])
    op.create_index('idx_analyses_penalty_reason', 'analyses', ['penalty_reason'])
    
    # Add check constraints for INVEST scores (1-5 range)
    op.create_check_constraint(
        'ck_analyses_independent_score_range',
        'analyses',
        'independent_score IS NULL OR (independent_score >= 1 AND independent_score <= 5)'
    )
    op.create_check_constraint(
        'ck_analyses_negotiable_score_range',
        'analyses',
        'negotiable_score IS NULL OR (negotiable_score >= 1 AND negotiable_score <= 5)'
    )
    op.create_check_constraint(
        'ck_analyses_valuable_score_range',
        'analyses',
        'valuable_score IS NULL OR (valuable_score >= 1 AND valuable_score <= 5)'
    )
    op.create_check_constraint(
        'ck_analyses_estimable_score_range',
        'analyses',
        'estimable_score IS NULL OR (estimable_score >= 1 AND estimable_score <= 5)'
    )
    op.create_check_constraint(
        'ck_analyses_small_score_range',
        'analyses',
        'small_score IS NULL OR (small_score >= 1 AND small_score <= 5)'
    )
    op.create_check_constraint(
        'ck_analyses_testable_score_range',
        'analyses',
        'testable_score IS NULL OR (testable_score >= 1 AND testable_score <= 5)'
    )


def downgrade():
    """Remove INVEST fields from analyses table."""
    
    # Drop check constraints
    op.drop_constraint('ck_analyses_testable_score_range', 'analyses', type_='check')
    op.drop_constraint('ck_analyses_small_score_range', 'analyses', type_='check')
    op.drop_constraint('ck_analyses_estimable_score_range', 'analyses', type_='check')
    op.drop_constraint('ck_analyses_valuable_score_range', 'analyses', type_='check')
    op.drop_constraint('ck_analyses_negotiable_score_range', 'analyses', type_='check')
    op.drop_constraint('ck_analyses_independent_score_range', 'analyses', type_='check')
    
    # Drop indexes
    op.drop_index('idx_analyses_penalty_reason', table_name='analyses')
    op.drop_index('idx_analyses_invest_scores', table_name='analyses')
    
    # Drop columns
    op.drop_column('analyses', 'invest_analysis_text')
    op.drop_column('analyses', 'penalty_reason')
    op.drop_column('analyses', 'has_acceptance_criteria')
    op.drop_column('analyses', 'testable_score')
    op.drop_column('analyses', 'small_score')
    op.drop_column('analyses', 'estimable_score')
    op.drop_column('analyses', 'valuable_score')
    op.drop_column('analyses', 'negotiable_score')
    op.drop_column('analyses', 'independent_score')