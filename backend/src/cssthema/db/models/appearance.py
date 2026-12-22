import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, ForeignKey, LargeBinary, String, func
from sqlalchemy.orm import Mapped, mapped_column

from cssthema.db.base import Base


class AppearanceImage(Base):
    """Logo of achtergrond van het dashboard zelf (Beheer > Uiterlijk van LookForge).

    Alleen PNG, JPEG of WebP (gecontroleerd op de eerste bytes), nooit SVG.
    """

    __tablename__ = "appearance_images"
    __table_args__ = (
        CheckConstraint("kind IN ('logo', 'achtergrond')", name="appearance_images_kind"),
        CheckConstraint(
            "mime IN ('image/png', 'image/jpeg', 'image/webp')", name="appearance_images_mime"
        ),
    )

    kind: Mapped[str] = mapped_column(String(20), primary_key=True)
    mime: Mapped[str] = mapped_column(String(20))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    sha256: Mapped[str] = mapped_column(String(64))
    updated_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
