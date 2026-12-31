"""Document counts and freshness timestamps, read from the catalog."""

from __future__ import annotations


def native_documents_are_authoritative() -> bool:
    """True when the native ledger holds the documents themselves."""
    from app.services.search_service import NATIVE_DOCUMENT_SOURCE, _configured_document_source_type

    try:
        return _configured_document_source_type() == NATIVE_DOCUMENT_SOURCE
    except RuntimeError:
        return False


def vault_document_count_sql() -> str:
    """`COUNT(*)` of a vault's documents, bound to `$1 = vault id`."""
    return "SELECT COUNT(*) FROM documents WHERE vault_id = $1"


def scoped_document_count_sql() -> str:
    """Count documents in an authorized UUID array bound to `$1`."""
    return "SELECT COUNT(*) FROM documents WHERE vault_id = ANY($1::uuid[])"


def vault_last_activity_sql() -> str:
    """Newest `(updated_at, created_by)` in a vault, bound to `$1 = vault id`."""
    return (
        "SELECT updated_at, created_by FROM documents WHERE vault_id = $1 "
        "ORDER BY updated_at DESC LIMIT 1"
    )


def instance_document_count_sql() -> str:
    """`COUNT(*)` of every document in the installation. No parameters."""
    return "SELECT COUNT(*) FROM documents"
