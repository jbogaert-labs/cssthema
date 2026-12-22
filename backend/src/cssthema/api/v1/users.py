"""Gebruikersbeheer (alleen Admin): wie er is, met welke rol, en de recente aanmeldingen.

Een Authentik-gebruiker volgt standaard zijn groepen (bij elke aanmelding opnieuw). Zet een
admin hier een rol vast, dan geldt die tot hij "volgt groepen" weer aanzet. Je eigen rol of
account kan je hier niet wijzigen: zo sluit een admin zichzelf nooit buiten.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from cssthema.api.deps import CurrentUser, DbSession, EnvSettings, client_ip, refuse_api_key
from cssthema.api.errors import Problem, ProblemError
from cssthema.db.models import AuditLog, User
from cssthema.db.models.enums import UserRole
from cssthema.domain.auth import oidc
from cssthema.repositories import users as user_repo
from cssthema.services import accounts, oidc_login

router = APIRouter(prefix="/users", tags=["users"])

Source = Literal["lokaal", "oidc", "systeem"]


async def require_admin(user: CurrentUser) -> User:
    if user.role != UserRole.ADMIN:
        raise ProblemError(
            403,
            "forbidden_role",
            "Alleen voor admins",
            detail="Gebruikersbeheer vraagt de rol Admin.",
        )
    return user


Admin = Annotated[User, Depends(require_admin)]


class UserOut(BaseModel):
    id: uuid.UUID
    email: str | None
    display_name: str
    role: UserRole
    source: Source
    follows_groups: bool = Field(description="Rol komt bij elke aanmelding uit Authentik.")
    is_active: bool
    mfa: bool | None = Field(description="Lokaal account: MFA ingesteld. Anders null.")
    sso_linked: bool = Field(
        default=False,
        description="Lokaal account dat ook via Authentik binnenkomt (gekoppeld, R15-1).",
    )
    last_login_at: datetime | None
    is_me: bool


class UserUpdate(BaseModel):
    role: UserRole | None = None
    follows_groups: bool | None = None
    is_active: bool | None = None


class NewAccount(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    role: UserRole = UserRole.VIEWER
    display_name: str | None = Field(default=None, max_length=120)


class OneTimePassword(BaseModel):
    """Eenmalig wachtwoord: alleen in dit antwoord, nergens anders te zien."""

    user: UserOut
    one_time_password: str
    valid_hours: int


class LoginEvent(BaseModel):
    at: datetime
    action: str
    ok: bool
    user_id: uuid.UUID | None
    display_name: str | None
    ip: str | None
    detail: dict[str, Any]


def _source(user: User) -> Source:
    if user.oidc_subject.startswith(accounts.LOCAL_PREFIX):
        return "lokaal"
    if user.oidc_subject.startswith(oidc.SUBJECT_PREFIX):
        return "oidc"
    return "systeem"


def _out(user: User, me: User) -> UserOut:
    source = _source(user)
    return UserOut(
        id=user.id,
        email=user.email,
        display_name=user_repo.shown_name(user.id, user.display_name),
        role=user.role,
        source=source,
        follows_groups=source == "oidc" and not user.role_override,
        is_active=user.is_active,
        mfa=(user.totp_secret is not None) if source == "lokaal" else None,
        sso_linked=source == "lokaal" and user.sso_subject is not None,
        last_login_at=user.last_login_at,
        is_me=user.id == me.id,
    )


@router.get("", response_model=list[UserOut], operation_id="users_list")
async def list_users(session: DbSession, me: Admin) -> list[UserOut]:
    """Alle gebruikers, laatst aangemeld eerst."""
    result = await session.execute(
        select(User).order_by(User.last_login_at.desc().nulls_last(), User.display_name)
    )
    return [_out(user, me) for user in result.scalars()]


@router.patch(
    "/{user_id}",
    response_model=UserOut,
    operation_id="users_update",
    responses={
        404: {"model": Problem, "description": "Gebruiker niet gevonden"},
        409: {"model": Problem, "description": "Je eigen account of een ongeldige combinatie"},
    },
)
async def update_user(
    user_id: uuid.UUID, body: UserUpdate, request: Request, session: DbSession, me: Admin
) -> UserOut:
    user = await session.get(User, user_id)
    if user is None:
        raise ProblemError(404, "not_found", "Gebruiker niet gevonden")
    if user.id == me.id:
        raise ProblemError(
            409,
            "own_account",
            "Je eigen account kan je hier niet wijzigen",
            detail="Zo sluit je jezelf niet buiten. Laat een andere admin het doen.",
        )
    if body.follows_groups and _source(user) != "oidc":
        raise ProblemError(
            409,
            "not_oidc",
            "Alleen Authentik-gebruikers volgen groepen",
            detail="Een lokaal account heeft altijd een vaste rol.",
        )
    changes: dict[str, Any] = {}
    if body.role is not None and body.role != user.role:
        changes["role"] = [user.role.value, body.role.value]
        user.role = body.role
        user.role_override = True
    if body.follows_groups is not None and body.role is None:
        override = not body.follows_groups
        if override != user.role_override:
            changes["follows_groups"] = body.follows_groups
            user.role_override = override
    if body.is_active is not None and body.is_active != user.is_active:
        changes["is_active"] = body.is_active
        user.is_active = body.is_active
        # Uitschakelen meldt meteen af: de sessiecookie klopt dan niet meer.
        user.session_version = (user.session_version or 0) + 1
    if changes:
        session.add(
            AuditLog(
                actor_user_id=me.id,
                action="user.update",
                entity_type="user",
                entity_id=user.id,
                ip=client_ip(request),
                changes=changes,
            )
        )
        await session.commit()
    return _out(user, me)


@router.post(
    "/{user_id}/sso-unlink",
    response_model=UserOut,
    operation_id="users_sso_unlink",
    responses={
        404: {"model": Problem, "description": "Gebruiker niet gevonden"},
        409: {"model": Problem, "description": "Je eigen account, of niet gekoppeld"},
    },
)
async def sso_unlink_user(
    user_id: uuid.UUID, request: Request, session: DbSession, me: Admin
) -> UserOut:
    """Authentik ontkoppelen voor een ander lokaal account (R16-5).

    Voor als iemand zijn Authentik-account kwijt is of het gelekt is. Het lokale wachtwoord en
    MFA blijven; de sessies van het account worden ongeldig. Auditregel `account.sso_unlinked`
    met de admin als actor.
    """
    user = await session.get(User, user_id)
    if user is None:
        raise ProblemError(404, "not_found", "Gebruiker niet gevonden")
    if user.id == me.id:
        raise ProblemError(
            409,
            "own_account",
            "Je eigen koppeling haal je weg in Instellingen",
            detail="Daar vraagt LookForge je wachtwoord en MFA-code.",
        )
    if _source(user) != "lokaal" or user.sso_subject is None:
        raise ProblemError(
            409,
            "not_linked",
            "Dit account is niet aan Authentik gekoppeld",
            detail="Alleen een lokaal account met een Authentik-koppeling kan ontkoppeld worden.",
        )
    await oidc_login.unlink(session, user, ip=client_ip(request), by=me)
    return _out(user, me)


_OWN_OR_MISSING: dict[int | str, dict[str, Any]] = {
    403: {"model": Problem, "description": "Geen admin, of met een API-key"},
    404: {"model": Problem, "description": "Gebruiker niet gevonden"},
    409: {"model": Problem, "description": "Je eigen account, of geen lokaal account"},
}


async def _other_local(session: DbSession, user_id: uuid.UUID, me: User) -> User:
    """Een ander lokaal account: je eigen wachtwoord en MFA wijzig je in Instellingen."""
    user = await session.get(User, user_id, with_for_update=True)
    if user is None:
        raise ProblemError(404, "not_found", "Gebruiker niet gevonden")
    if user.id == me.id:
        raise ProblemError(
            409,
            "own_account",
            "Je eigen wachtwoord en MFA wijzig je in Instellingen",
            detail="Daar vraagt LookForge je huidige wachtwoord en MFA-code.",
        )
    if _source(user) != "lokaal":
        raise ProblemError(
            409,
            "not_local",
            "Geen lokaal account",
            detail="Wachtwoord en MFA van een Authentik-gebruiker beheer je in Authentik.",
        )
    return user


@router.post(
    "",
    response_model=OneTimePassword,
    status_code=status.HTTP_201_CREATED,
    operation_id="users_create",
    dependencies=[Depends(refuse_api_key)],
    responses={
        403: {"model": Problem, "description": "Geen admin, of met een API-key"},
        409: {"model": Problem, "description": "Er is al een account met dit e-mailadres"},
        422: {"model": Problem, "description": "Ongeldig e-mailadres"},
    },
)
async def create_user(
    body: NewAccount, request: Request, session: DbSession, settings: EnvSettings, me: Admin
) -> OneTimePassword:
    """Nieuw lokaal account, zoals `cssthema-account new`. Antwoordt één keer met een eenmalig
    wachtwoord; bij de eerste aanmelding kiest de gebruiker een eigen wachtwoord en stelt hij
    MFA in. Alleen vanuit het dashboard (geen API-key)."""
    hours = settings.temp_password_hours
    user, temp = await accounts.create_local(
        session,
        body.email,
        role=body.role,
        display_name=body.display_name.strip() if body.display_name else None,
        hours=hours,
        actor=me,
        ip=client_ip(request),
    )
    await session.commit()
    return OneTimePassword(user=_out(user, me), one_time_password=temp, valid_hours=hours)


@router.post(
    "/{user_id}/password",
    response_model=OneTimePassword,
    operation_id="users_new_password",
    dependencies=[Depends(refuse_api_key)],
    responses=_OWN_OR_MISSING,
)
async def new_password(
    user_id: uuid.UUID, request: Request, session: DbSession, settings: EnvSettings, me: Admin
) -> OneTimePassword:
    """Een eenmalig wachtwoord voor een ander lokaal account (wachtwoord vergeten). MFA blijft
    zoals het was; alle sessies van het account worden afgemeld."""
    user = await _other_local(session, user_id, me)
    hours = settings.temp_password_hours
    temp = await accounts.new_password_by_admin(
        session, user, hours=hours, actor=me, ip=client_ip(request)
    )
    await session.commit()
    return OneTimePassword(user=_out(user, me), one_time_password=temp, valid_hours=hours)


@router.post(
    "/{user_id}/mfa-reset",
    response_model=UserOut,
    operation_id="users_reset_mfa",
    dependencies=[Depends(refuse_api_key)],
    responses=_OWN_OR_MISSING,
)
async def reset_mfa(user_id: uuid.UUID, request: Request, session: DbSession, me: Admin) -> UserOut:
    """MFA wissen voor een ander lokaal account (toestel kwijt). Het wachtwoord blijft; bij de
    volgende aanmelding stelt de gebruiker MFA opnieuw in. Alle sessies worden afgemeld."""
    user = await _other_local(session, user_id, me)
    accounts.reset_mfa_by_admin(session, user, actor=me, ip=client_ip(request))
    await session.commit()
    return _out(user, me)


@router.get("/logins", response_model=list[LoginEvent], operation_id="users_logins")
async def recent_logins(
    session: DbSession,
    me: Admin,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[LoginEvent]:
    """Recente aanmeldingen, geweigerde aanmeldingen, resets en wijzigingen (auditlog)."""
    del me
    result = await session.execute(
        select(AuditLog, User.display_name)
        .outerjoin(User, User.id == AuditLog.entity_id)
        .where(AuditLog.entity_type == "user")
        .order_by(AuditLog.at.desc(), AuditLog.id.desc())
        .limit(limit)
    )
    return [
        LoginEvent(
            at=log.at,
            action=log.action,
            ok=not log.action.endswith("_denied"),
            user_id=log.entity_id,
            display_name=name,
            ip=str(log.ip) if log.ip else None,
            detail=log.changes or {},
        )
        for log, name in result.all()
    ]
