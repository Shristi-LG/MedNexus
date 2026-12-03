"""records, booking constraints and exports

- Moves clinical data out of appointments into medical_records and prescription_items,
  migrating the v1 JSON prescription blob (medicines become prescription items; free-text
  prescription notes and tests are kept in treatment_notes).
- Adds appointments.visit_type and doctor_profiles.slot_minutes.
- Exclusion constraints: a doctor's or a patient's non-cancelled appointments never
  overlap, and a doctor's availability blocks never overlap (btree_gist, from 0001).
- Adds export_jobs for CSV exports.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-03 13:10:00

"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None

visit_type = postgresql.ENUM('consultation', 'follow_up', 'emergency', name='visit_type')
export_status = postgresql.ENUM('pending', 'running', 'done', 'failed', name='export_status')

ACTIVE = "status <> 'cancelled'"
PERIOD = 'tstzrange(starts_at, ends_at)'

MIGRATE_RECORDS = """
INSERT INTO medical_records (appointment_id, diagnosis, treatment_notes, created_by,
                             created_at, updated_at)
SELECT a.id,
       COALESCE(NULLIF(btrim(a.diagnosis), ''), 'Not recorded'),
       NULLIF(concat_ws(E'\\n\\n',
           NULLIF(btrim(a.treatment_notes), ''),
           CASE WHEN NULLIF(btrim(a.prescription->>'prescription_text'), '') IS NOT NULL
                 AND btrim(a.prescription->>'prescription_text')
                     IS DISTINCT FROM btrim(a.treatment_notes)
                THEN 'Prescription notes: ' || btrim(a.prescription->>'prescription_text') END,
           CASE WHEN NULLIF(btrim(a.prescription->>'test_done'), '') IS NOT NULL
                THEN 'Tests done: ' || btrim(a.prescription->>'test_done') END
       ), ''),
       a.doctor_id, a.updated_at, a.updated_at
FROM appointments a
WHERE NULLIF(btrim(a.diagnosis), '') IS NOT NULL
   OR NULLIF(btrim(a.treatment_notes), '') IS NOT NULL
   OR NULLIF(btrim(a.prescription->>'prescription_text'), '') IS NOT NULL
   OR (jsonb_typeof(a.prescription->'medicines') = 'array'
       AND jsonb_array_length(a.prescription->'medicines') > 0)
"""

MIGRATE_MEDICINES = """
INSERT INTO prescription_items (record_id, medicine, created_at, updated_at)
SELECT r.id, btrim(m.value), r.created_at, r.created_at
FROM medical_records r
JOIN appointments a ON a.id = r.appointment_id
CROSS JOIN LATERAL jsonb_array_elements_text(
    CASE WHEN jsonb_typeof(a.prescription->'medicines') = 'array'
         THEN a.prescription->'medicines' ELSE '[]'::jsonb END
) AS m(value)
WHERE btrim(m.value) <> ''
"""

MIGRATE_VISIT_TYPES = """
UPDATE appointments
SET visit_type = CASE regexp_replace(lower(btrim(prescription->>'visit_type')), '[ -]', '_', 'g')
    WHEN 'follow_up' THEN 'follow_up'::visit_type
    WHEN 'followup' THEN 'follow_up'::visit_type
    WHEN 'emergency' THEN 'emergency'::visit_type
    ELSE 'consultation'::visit_type END
WHERE prescription ? 'visit_type'
"""

RESTORE_V1_COLUMNS = """
UPDATE appointments a
SET diagnosis = r.diagnosis,
    treatment_notes = r.treatment_notes,
    prescription = jsonb_build_object(
        'prescription_text', '',
        'test_done', '',
        'visit_type', a.visit_type::text,
        'medicines', COALESCE(
            (SELECT jsonb_agg(concat_ws(' ', p.medicine, p.dosage, p.frequency) ORDER BY p.id)
             FROM prescription_items p WHERE p.record_id = r.id),
            '[]'::jsonb))
FROM medical_records r
WHERE r.appointment_id = a.id
"""


def _timestamps():
    return [
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    ]


def upgrade():
    bind = op.get_bind()
    visit_type.create(bind, checkfirst=True)
    export_status.create(bind, checkfirst=True)

    op.add_column('appointments', sa.Column(
        'visit_type', postgresql.ENUM(name='visit_type', create_type=False),
        server_default='consultation', nullable=False))
    op.add_column('doctor_profiles', sa.Column(
        'slot_minutes', sa.SmallInteger(), server_default='30', nullable=False))
    op.create_check_constraint(
        op.f('ck_doctor_profiles_slot_minutes_range'), 'doctor_profiles',
        'slot_minutes BETWEEN 5 AND 240')

    op.create_table(
        'medical_records',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column('appointment_id', sa.BigInteger(), nullable=False),
        sa.Column('diagnosis', sa.Text(), nullable=False),
        sa.Column('treatment_notes', sa.Text(), nullable=True),
        sa.Column('created_by', sa.BigInteger(), nullable=False),
        *_timestamps(),
        sa.ForeignKeyConstraint(['appointment_id'], ['appointments.id'], name=op.f('fk_medical_records_appointment_id_appointments')),
        sa.ForeignKeyConstraint(['created_by'], ['users.id'], name=op.f('fk_medical_records_created_by_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_medical_records')),
        sa.UniqueConstraint('appointment_id', name=op.f('uq_medical_records_appointment_id')),
    )
    op.create_table(
        'prescription_items',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column('record_id', sa.BigInteger(), nullable=False),
        sa.Column('medicine', sa.Text(), nullable=False),
        sa.Column('dosage', sa.Text(), nullable=True),
        sa.Column('frequency', sa.Text(), nullable=True),
        sa.Column('duration_days', sa.SmallInteger(), nullable=True),
        sa.Column('instructions', sa.Text(), nullable=True),
        *_timestamps(),
        sa.CheckConstraint('duration_days > 0', name=op.f('ck_prescription_items_duration_days_positive')),
        sa.ForeignKeyConstraint(['record_id'], ['medical_records.id'], name=op.f('fk_prescription_items_record_id_medical_records'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_prescription_items')),
    )
    op.create_index(op.f('ix_prescription_items_record_id'), 'prescription_items', ['record_id'], unique=False)

    op.execute(MIGRATE_RECORDS)
    op.execute(MIGRATE_MEDICINES)
    op.execute(MIGRATE_VISIT_TYPES)
    op.drop_column('appointments', 'diagnosis')
    op.drop_column('appointments', 'treatment_notes')
    op.drop_column('appointments', 'prescription')

    # (op.create_exclude_constraint cannot take the tstzrange() expression.)
    op.execute(
        "ALTER TABLE appointments ADD CONSTRAINT ex_appointments_doctor_no_overlap "
        f"EXCLUDE USING gist (doctor_id WITH =, {PERIOD} WITH &&) WHERE ({ACTIVE})")
    op.execute(
        "ALTER TABLE appointments ADD CONSTRAINT ex_appointments_patient_no_overlap "
        f"EXCLUDE USING gist (patient_id WITH =, {PERIOD} WITH &&) WHERE ({ACTIVE})")
    op.execute(
        "ALTER TABLE availability_blocks ADD CONSTRAINT ex_availability_blocks_no_overlap "
        f"EXCLUDE USING gist (doctor_id WITH =, {PERIOD} WITH &&)")

    op.create_table(
        'export_jobs',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('requested_by', sa.BigInteger(), nullable=False),
        sa.Column('patient_id', sa.BigInteger(), nullable=False),
        sa.Column('visit_type', postgresql.ENUM(name='visit_type', create_type=False), nullable=True),
        sa.Column('status', postgresql.ENUM(name='export_status', create_type=False), server_default='pending', nullable=False),
        sa.Column('row_count', sa.Integer(), nullable=True),
        sa.Column('content', sa.Text(), nullable=True),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('expires_at', sa.DateTime(timezone=True), nullable=True),
        *_timestamps(),
        sa.ForeignKeyConstraint(['patient_id'], ['patient_profiles.user_id'], name=op.f('fk_export_jobs_patient_id_patient_profiles')),
        sa.ForeignKeyConstraint(['requested_by'], ['users.id'], name=op.f('fk_export_jobs_requested_by_users')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_export_jobs')),
    )
    op.create_index(op.f('ix_export_jobs_requested_by'), 'export_jobs', ['requested_by'], unique=False)


def downgrade():
    op.drop_index(op.f('ix_export_jobs_requested_by'), table_name='export_jobs')
    op.drop_table('export_jobs')

    op.drop_constraint('ex_availability_blocks_no_overlap', 'availability_blocks')
    op.drop_constraint('ex_appointments_patient_no_overlap', 'appointments')
    op.drop_constraint('ex_appointments_doctor_no_overlap', 'appointments')

    op.add_column('appointments', sa.Column('prescription', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.add_column('appointments', sa.Column('treatment_notes', sa.Text(), nullable=True))
    op.add_column('appointments', sa.Column('diagnosis', sa.Text(), nullable=True))
    op.execute(RESTORE_V1_COLUMNS)

    op.drop_index(op.f('ix_prescription_items_record_id'), table_name='prescription_items')
    op.drop_table('prescription_items')
    op.drop_table('medical_records')

    op.drop_constraint(op.f('ck_doctor_profiles_slot_minutes_range'), 'doctor_profiles')
    op.drop_column('doctor_profiles', 'slot_minutes')
    op.drop_column('appointments', 'visit_type')

    bind = op.get_bind()
    export_status.drop(bind, checkfirst=True)
    visit_type.drop(bind, checkfirst=True)
