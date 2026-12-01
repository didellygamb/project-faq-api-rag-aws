"""Registro mínimo de requisições HTTP, sem conteúdo ou identificação do usuário."""
import json


class RequestLoggingMiddleware:
    """Uma linha por requisição recebida, antes do processamento da rota."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            # Não registrar URL, query string, headers, corpo, IP, senha ou token.
            try:
                print(json.dumps({"event": "api_request", "method": scope.get("method", "UNKNOWN")}), flush=True)
            except OSError:
                # Falha de log não deve impedir o atendimento da requisição.
                pass
        await self.app(scope, receive, send)
