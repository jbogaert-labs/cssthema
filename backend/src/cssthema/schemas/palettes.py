"""Schema's voor paletten."""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class Palette(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    tokens: dict[str, str] = Field(
        description="Design tokens; in gecompileerde CSS als `--ct-<naam>`.",
        examples=[{"bg": "#2e3440", "fg": "#eceff4", "radius": "6px"}],
    )
    is_builtin: bool
    theme_count: int = Field(description="Aantal (niet-verwijderde) thema's met dit palet.")
    published: bool = Field(description="Staat (een versie van) dit palet in de themaset?")
    publish_pending: bool = Field(
        description="Naam of tokens verschillen van wat in de themaset staat."
    )
    created_at: datetime
    updated_at: datetime


MAX_TOKENS = 100
# Alle tokens van één palet samen, en van alle gepubliceerde paletten samen: elke app met de
# themaset laadt ze in één stylesheet.
MAX_PALETTE_BYTES = 32 * 1024
MAX_PUBLISHED_BYTES = 256 * 1024


class PaletteCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, max_length=64, description="Leeg: uit de naam.")
    tokens: dict[str, str] | None = Field(
        default=None, description="Leeg met `from_palette_id`: de tokens van dat palet."
    )
    from_palette_id: uuid.UUID | None = Field(default=None, description="Dupliceren.")


class PaletteUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    tokens: dict[str, str] | None = None
    if_updated_at: datetime | None = Field(
        default=None,
        description="Hoort bij deze `updated_at`. Is er intussen iets anders bewaard, dan volgt "
        "409 en verandert er niets. Leeg = geen controle.",
    )
