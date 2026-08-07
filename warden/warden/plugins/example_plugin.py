"""
Example plugin. Copy this into ~/.local/share/warden/plugins/ (and rename
it) to start writing your own. Any of the three functions below are
optional — only define the ones you need.
"""
import logging

log = logging.getLogger("warden.plugin.example")


def on_request(flow):
    """Runs before each request is forwarded. `flow` is a mitmproxy
    HTTPFlow — see https://docs.mitmproxy.org/stable/api/mitmproxy/http.html
    Example: tag every request to a given host.
    """
    if "example.com" in flow.request.host:
        log.info("Saw a request to example.com: %s %s", flow.request.method, flow.request.path)


def on_response(flow):
    """Runs once the response comes back, before it reaches the client.
    Example: flag interesting response headers.
    """
    if "X-Debug" in flow.response.headers:
        log.info("Found X-Debug header on %s", flow.request.pretty_url)


def register(app):
    """Runs once at startup with the WardenApp instance. Use this for
    one-time setup — e.g. opening a log file, loading a wordlist, etc.

    `app.ai` is a ready-to-use OllamaClient hitting your local Ollama
    server, so plugins can call a local model directly:

        models = app.ai.list_models()
        reply = app.ai.chat(models[0], [
            {"role": "user", "content": "Summarize this in one line: ..."}
        ])

    See core/ollama_client.py for the full API (including streaming via
    stream_callback). Nothing here leaves your machine.
    """
    log.info("Example plugin registered")
