"""remove_break_start_break_end_from_work_schedules

Revision ID: 9e54d6763d01
Revises: 55923f5c2cf4
Create Date: 2025-11-19 08:41:50.344237

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9e54d6763d01'
down_revision: Union[str, Sequence[str], None] = '55923f5c2cf4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    Remove break_start e break_end do WorkSchedule.

    Intervalos agora são gerenciados exclusivamente via ProfessionalBreak.
    """
    # Remover constraint de break (se existir)
    op.drop_constraint('valid_break_hours', 'work_schedules', type_='check')

    # Remover colunas
    op.drop_column('work_schedules', 'break_start')
    op.drop_column('work_schedules', 'break_end')


def downgrade() -> None:
    """
    Reverter remoção das colunas.

    ATENÇÃO: Esta reversão pode resultar em perda de dados!
    As informações de breaks foram movidas para professional_breaks.
    """
    # Adicionar colunas de volta
    op.add_column('work_schedules', sa.Column('break_start', sa.TIME(), nullable=True))
    op.add_column('work_schedules', sa.Column('break_end', sa.TIME(), nullable=True))

    # Recriar constraint
    op.create_check_constraint(
        'valid_break_hours',
        'work_schedules',
        '(break_start IS NULL AND break_end IS NULL) OR '
        '(break_start IS NOT NULL AND break_end IS NOT NULL AND break_end > break_start)'
    )
