from typing import TYPE_CHECKING

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin, id_column

if TYPE_CHECKING:
    from app.models.doctor import DoctorProfile


class Department(TimestampMixin, db.Model):
    __tablename__ = "departments"

    id: Mapped[int] = id_column()
    name: Mapped[str] = mapped_column(sa.Text, unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text)

    doctors: Mapped[list["DoctorProfile"]] = relationship(back_populates="department")
