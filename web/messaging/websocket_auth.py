from channels.db import database_sync_to_async
from django.contrib.auth.models import AnonymousUser
from knox.auth import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed


class TokenAuthMiddleware:
    """Authenticate WebSocket connections with the same Knox token as REST."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode("latin1")
        user = AnonymousUser()

        parts = authorization.split()
        if len(parts) == 2 and parts[0].lower() == b"token".decode():
            try:
                user, _ = await database_sync_to_async(
                    TokenAuthentication().authenticate_credentials
                )(parts[1].encode("utf-8"))
            except AuthenticationFailed:
                pass

        scope["user"] = user
        return await self.app(scope, receive, send)


def TokenAuthMiddlewareStack(inner):
    return TokenAuthMiddleware(inner)
