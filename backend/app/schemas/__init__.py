"""Marshmallow request and response schemas, shared with the OpenAPI docs."""

from marshmallow import RAISE, Schema, fields, validate


class BaseSchema(Schema):
    class Meta:
        unknown = RAISE  # unknown fields are rejected, not silently dropped
        ordered = True


class PageQuery(BaseSchema):
    page = fields.Int(load_default=1, validate=validate.Range(min=1))
    per_page = fields.Int(load_default=20, validate=validate.Range(min=1, max=100))


def page_of(item_schema: type[Schema], name: str) -> type[Schema]:
    """Response envelope for a paginated list: items, page, per_page, total."""
    return type(
        name,
        (BaseSchema,),
        {
            "items": fields.List(fields.Nested(item_schema), required=True),
            "page": fields.Int(required=True),
            "per_page": fields.Int(required=True),
            "total": fields.Int(required=True),
        },
    )


class MessageSchema(BaseSchema):
    message = fields.Str(required=True)


def trimmed(**kwargs) -> fields.Str:
    """A string field that must not be blank, with a max length."""
    max_len = kwargs.pop("max", 200)
    return fields.Str(validate=validate.Length(min=1, max=max_len), **kwargs)
