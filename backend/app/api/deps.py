"""Common API dependencies for UniPilot backend.

Provides shared dependencies such as database session, authenticated user retrieval,
settings, and typed annotations for FastAPI endpoint signatures.
"""

from typing import Annotated
from fastapi import Depends

from app.config.settings import Settings, get_settings
from app.core.auth import CurrentUser, get_current_active_user, get_current_user
from app.core.security import oauth2_scheme
from app.database.session import AsyncSession, get_db

# Type Aliases for Clean Dependency Injection in Route Handlers
DbSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
CurrentUserDep = Annotated[CurrentUser, Depends(get_current_user)]
ActiveUserDep = Annotated[CurrentUser, Depends(get_current_active_user)]
TokenDep = Annotated[str, Depends(oauth2_scheme)]

__all__ = [
    "get_db",
    "get_settings",
    "get_current_user",
    "get_current_active_user",
    "oauth2_scheme",
    "DbSession",
    "AppSettings",
    "CurrentUserDep",
    "ActiveUserDep",
    "TokenDep",
]
