from marshmallow import fields, pre_load, validate

from app.models import Role
from app.schemas import BaseSchema, trimmed
from app.schemas.users import UserSchema


class SignupSchema(BaseSchema):
    full_name = trimmed(max=120, required=True)
    email = fields.Email(required=True)
    password = fields.Str(required=True, load_only=True, validate=validate.Length(min=8, max=128))

    @pre_load
    def strip(self, data, **_):
        if isinstance(data, dict):
            for key in ("full_name", "email"):
                if isinstance(data.get(key), str):
                    data[key] = data[key].strip()
        return data


class LoginSchema(BaseSchema):
    email = fields.Str(required=True, validate=validate.Length(min=1, max=254))
    password = fields.Str(required=True, load_only=True, validate=validate.Length(min=1, max=128))
    # Optional: if given, it must match the account's role (the sign-in page sends it).
    role = fields.Enum(Role, by_value=True)


class TokenPairSchema(BaseSchema):
    access_token = fields.Str(required=True)
    refresh_token = fields.Str(required=True)


class AuthResponseSchema(TokenPairSchema):
    user = fields.Nested(UserSchema, required=True)


class LogoutSchema(BaseSchema):
    refresh_token = fields.Str()
