"""Drop the per-row updated_at triggers from vault tables.

The row API already sets `updated_at` in its UPDATE.
"""


async def migrate(conn=None):
    if conn is None:
        from app.db.postgres import get_pool

        pool = await get_pool()
        async with pool.acquire() as connection:
            await migrate(connection)
        return
    rows = await conn.fetch(
        "SELECT tgrelid::regclass::text AS tbl FROM pg_trigger "
        "WHERE tgname = 'akb_set_updated_at_trigger' AND NOT tgisinternal"
    )
    for row in rows:
        await conn.execute(f"DROP TRIGGER IF EXISTS akb_set_updated_at_trigger ON {row['tbl']}")
