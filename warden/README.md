# Warden

A native, Fedora-first web security auditing tool — an intercepting proxy
with request replay, traffic filtering, and a Python plugin API. Inspired
by Caido/Burp Suite, built from scratch on GTK4 + libadwaita.

This is a **v1 skeleton**: every major subsystem (proxy capture, storage,
filtering, replay, plugins, UI shell) is wired up and runnable, but each
one is intentionally minimal so you can grow it in whatever direction you
care about most.

## Architecture

```
warden/
  core/
    proxy.py      - mitmproxy addon that captures every request/response
    storage.py    - SQLite-backed flow store
    query.py      - tiny filter language ("host contains \"api\" and status == 200")
    plugins.py    - loads user .py files from ~/.local/share/warden/plugins/
    repeater.py   - raw-socket request replay ("Repeater" tab)
    ollama_client.py - minimal client for a local Ollama server
  ui/
    app.py        - Adw.Application entry point
    window.py     - main window: sidebar traffic list + filter bar + detail pane
    widgets/       - individual GTK widgets (traffic list, request viewer, repeater, AI panel)
  plugins/
    example_plugin.py - sample plugin showing the on_request/on_response hooks
packaging/
  warden.spec              - RPM spec skeleton
  io.github.you.Warden.desktop
scripts/
  install-ca.sh  - installs the mitmproxy-generated CA into Fedora's trust store
```

**Why mitmproxy underneath?** TLS interception done wrong is a security
bug in your own tool (bad cert validation, downgrade issues, etc). mitmproxy
is a mature, audited library for exactly that problem. Everything users
will actually *feel* — the UI, the filter language, replay, plugins — is
custom-built here, not borrowed.

## Setup on Fedora

```bash
sudo dnf install python3-gobject gtk4-devel libadwaita-devel python3-pip
python3 -m venv .venv
source .venv/bin/activate
pip install mitmproxy PyGObject
```

## Run

```bash
python -m warden
```

First run generates a CA cert at `~/.mitmproxy/mitmproxy-ca-cert.pem`.
Install it into the system trust store so intercepted HTTPS sites don't
show cert warnings:

```bash
./scripts/install-ca.sh
```

Then point your browser's proxy settings at `127.0.0.1:8080`.

## Local AI (Ollama)

The **AI** tab uses whatever models you already have pulled locally via
[Ollama](https://ollama.com) — nothing is sent anywhere outside your
machine. Install Ollama, then:

```bash
ollama serve            # if it's not already running as a service
ollama pull llama3.1    # or any model you prefer
```

Warden talks to Ollama's default local API at `http://localhost:11434`.
If your Ollama is bound elsewhere, set `OLLAMA_HOST` before launching
Warden, e.g. `OLLAMA_HOST=localhost:11500 python -m warden`.

The AI tab has two modes:

- **Analyze** — select a request in the Proxy tab, switch to AI →
  Analyze, hit "Analyze selected request". The model gets the raw
  request/response and is prompted to flag concrete issues and suggest
  follow-up tests.
- **Chat** — freeform conversation with the model. Check "Include
  selected request as context" to attach whatever's selected in the
  Proxy tab to your next message.

Plugins can use the same client — `register(app)` receives the running
`WardenApp`, which exposes `app.ai` (an `OllamaClient`). See
`warden/plugins/example_plugin.py` for the shape of the call.

## Roadmap ideas (not yet built)

- Scanner (active checks: header issues, common misconfig probes)
- Multi-tab Repeater, request diffing
- WebSocket message inspector
- Scope/workspace management (multiple projects)
- Richer HTTPQL grammar (parentheses, regex match)
- Flatpak packaging for easy distribution
