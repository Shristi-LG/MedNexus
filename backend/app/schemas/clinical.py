from marshmallow import fields, pre_load, validate

from app.models import ExportStatus, VisitType
from app.schemas import BaseSchema, PageQuery, page_of, trimmed
from app.schemas.scheduling import AppointmentSchema


class PrescriptionItemSchema(BaseSchema):
    id = fields.Int(dump_only=True)
    medicine = trimmed(max=200, required=True)
    dosage = fields.Str(allow_none=True, validate=validate.Length(max=100))
    frequency = fields.Str(allow_none=True, validate=validate.Length(max=100))
    duration_days = fields.Int(allow_none=True, validate=validate.Range(min=1, max=365))
    instructions = fields.Str(allow_none=True, validate=validate.Length(max=500))

    @pre_load
    def blank_to_none(self, data, **_):
        if isinstance(data, dict):
            return {k: (None if v == "" and k != "medicine" else v) for k, v in data.items()}
        return data


class RecordInputSchema(BaseSchema):
    diagnosis = trimmed(max=2000, required=True)
    treatment_notes = fields.Str(allow_none=True, validate=validate.Length(max=10000))
    prescription_items = fields.List(
        fields.Nested(PrescriptionItemSchema), load_default=list, validate=validate.Length(max=30)
    )

    @pre_load
    def strip(self, data, **_):
        if isinstance(data, dict) and isinstance(data.get("diagnosis"), str):
            data = {**data, "diagnosis": data["diagnosis"].strip()}
        return data


class RecordSchema(BaseSchema):
    id = fields.Int(required=True)
    appointment_id = fields.Int(required=True)
    diagnosis = fields.Str(required=True)
    treatment_notes = fields.Str(allow_none=True)
    prescription_items = fields.List(fields.Nested(PrescriptionItemSchema), required=True)
    created_by = fields.Int(required=True)
    created_at = fields.AwareDateTime(required=True)
    updated_at = fields.AwareDateTime(required=True)


class HistoryEntrySchema(AppointmentSchema):
    record = fields.Nested(RecordSchema, allow_none=True)


HistoryPage = page_of(HistoryEntrySchema, "HistoryPage")


class HistoryQuerySchema(PageQuery):
    visit_type = fields.Enum(VisitType, by_value=True)


class ExportRequestSchema(BaseSchema):
    visit_type = fields.Enum(VisitType, by_value=True, allow_none=True)


class ExportJobSchema(BaseSchema):
    job_id = fields.UUID(attribute="id", required=True)
    status = fields.Enum(ExportStatus, by_value=True, required=True)
    patient_id = fields.Int(required=True)
    visit_type = fields.Enum(VisitType, by_value=True, allow_none=True)
    row_count = fields.Int(allow_none=True)
    error = fields.Str(allow_none=True)
    created_at = fields.AwareDateTime(required=True)
    completed_at = fields.AwareDateTime(allow_none=True)
    expires_at = fields.AwareDateTime(allow_none=True)
    download_url = fields.Function(
        lambda j: f"/api/v1/exports/{j.id}/download" if j.status == ExportStatus.DONE else None,
        allow_none=True,
    )


class AuditQuerySchema(PageQuery):
    actor_id = fields.Int()
    patient_id = fields.Int()
    action = fields.Str(validate=validate.Length(max=100))
    outcome = fields.Str(validate=validate.OneOf(["success", "denied"]))
    from_ = fields.AwareDateTime(data_key="from")
    to = fields.AwareDateTime()


class AuditLogSchema(BaseSchema):
    id = fields.Int(required=True)
    occurred_at = fields.AwareDateTime(required=True)
    actor_id = fields.Int(allow_none=True)
    actor_name = fields.Str(allow_none=True)
    actor_role = fields.Str(allow_none=True)
    action = fields.Str(required=True)
    resource_type = fields.Str(allow_none=True)
    resource_id = fields.Int(allow_none=True)
    patient_id = fields.Int(allow_none=True)
    patient_name = fields.Str(allow_none=True)
    outcome = fields.Str(required=True)
    request_id = fields.Str(allow_none=True)
    ip_address = fields.Str(allow_none=True)
    user_agent = fields.Str(allow_none=True)
    details = fields.Dict(required=True)


AuditLogPage = page_of(AuditLogSchema, "AuditLogPage")
