from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class OrganizationSettings(Base):
    __tablename__ = "organization_settings"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, default="AuditTest")
    logo_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    signature_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
