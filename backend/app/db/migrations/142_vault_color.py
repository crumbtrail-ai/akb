"""Give every vault a colour, and index publications by their expiry."""


async def migrate(conn=None):
    if conn is None:
        from app.db.postgres import get_pool

        pool = await get_pool()
        async with pool.acquire() as connection:
            await migrate(connection)
        return
    await conn.execute(
        """
        ALTER TABLE vaults ADD COLUMN IF NOT EXISTS color TEXT NOT NULL DEFAULT 'slate';
        CREATE INDEX IF NOT EXISTS idx_publications_expires_at
            ON publications (expires_at)
         WHERE expires_at IS NOT NULL;
        """
    )
