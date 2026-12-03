"""Server-side Supabase client for the shared-demo deployment."""

from functools import lru_cache

from supabase import Client, create_client

from config import (
    SUPABASE_SERVICE_ROLE_KEY,
    SUPABASE_URL,
    validate_storage_configuration,
)


@lru_cache(maxsize=1)
def get_supabase_client() -> Client:
    """Create one server-side client; credentials are never sent to the UI."""
    validate_storage_configuration()
    return create_client(SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY)


def clear_supabase_client_cache() -> None:
    """Clear the cached client for isolated tests or configuration changes."""
    get_supabase_client.cache_clear()
