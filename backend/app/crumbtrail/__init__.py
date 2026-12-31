"""Who is signed in, for the recorder beside the live app.

A request that comes through the recorder has an id. Its answer then names the signed-in user in a header, which the
recorder takes off again. On a private copy that a check makes, a recorded request can run as the person who made it.
That needs the key of the check and its mark in the copy's own database; the live app has neither. See shared.py.

shared.py and files_ran.py are Crumbtrail's own, unchanged. This file is for asyncpg.
"""

import logging
from collections.abc import Awaitable, Callable

import asyncpg

from . import files_ran, shared

logger = logging.getLogger(__name__)

_COPY_MARK = "SELECT 1 FROM crumbtrail_scan.copy_mark WHERE key_digest = $1"


def signed_in(user_id: str, token_id: str | None = None) -> None:
    """A personal access token may do less than its owner, so it is named by its own id."""
    now = shared.now()
    if now is not None and now.user is None:
        now.user = f"token:{token_id}" if token_id else user_id


async def run_as[T](find: Callable[[str], Awaitable[T | None]]) -> T | None:
    """The user a replayed request is to run as. None in every other case, so always on a live app."""
    now = shared.now()
    if now is None or now.run_as is None:
        return None
    try:
        return await find(now.run_as)
    except ValueError:
        return None  # not an id of this app: nobody


async def _look_for_mark() -> None:
    from app.db.postgres import get_pool

    try:
        async with (await get_pool()).acquire() as conn:
            holds = await conn.fetchval(_COPY_MARK, shared.digest()) is not None
    except (asyncpg.PostgresError, OSError):
        holds = False  # no such table: not a copy
    shared.copy_seen(holds)


class Crumbtrail:
    def __init__(self, app) -> None:
        self.app = app
        shared.warn_of_key()
        files_ran.listen()

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        given = {name.decode("latin-1"): value.decode("latin-1") for name, value in scope["headers"] if name.startswith(b"x-crumbtrail-")}
        sent = given.get("x-crumbtrail-request")
        if shared.must_ask(sent):
            await _look_for_mark()
        now = shared.request_of(sent, given.get("x-crumbtrail-run-as"), given.get("x-crumbtrail-replay-key"))
        if now.run_as is not None and not any(name == b"authorization" for name, _ in scope["headers"]):
            # The recorded token is not here. The app looks for one before it asks whose it is.
            scope = {**scope, "headers": [*scope["headers"], (b"authorization", b"Bearer of-a-replay")]}

        async def tell(message) -> None:
            if message["type"] == "http.response.start":
                told = [(name.lower().encode(), value.encode()) for name, value in shared.answer_headers(now).items()]
                message = {**message, "headers": [*message.get("headers", []), *told]}
            await send(message)

        token, files = shared.begin(now), files_ran.begin(now)
        try:
            await self.app(scope, receive, tell)
        finally:
            files_ran.end(files, now)
            shared.end(token)
