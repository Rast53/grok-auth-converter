# Grok Auth Converter

Static browser-only converter from a [Grok CLI](https://github.com/xai-org/grok) OAuth session (`~/.grok/auth.json`) to a CLIProxyAPI xAI credential JSON.

Live: **[grok.raclaw.ru](https://grok.raclaw.ru)**

## What it does

- Accepts pasted JSON or a local `auth.json` file from Grok CLI
- Extracts `access_token`, `refresh_token`, `email`, `user_id`, and JWT expiry
- Produces `xai-{email}.json` for CLIProxyAPI import
- Runs fully in the browser — tokens are never uploaded anywhere

## Why

CLIProxyAPI supports multi-account xAI Grok with round-robin rotation and automatic quota failover. But adding a new account requires an OAuth credential file in a specific format. The Grok CLI stores the same OAuth data — just in a different structure. This converter bridges the two.

## Usage

### Web (recommended)

1. Open [grok.raclaw.ru](https://grok.raclaw.ru)
2. Drag & drop `~/.grok/auth.json` or paste its contents
3. Download the converted `xai-*.json` file
4. Place it in your CLIProxyAPI `auth-dir` (CPA auto-discovers it)

### CLI script

```bash
# Extract from local Grok CLI
./grok-auth-extract.py ~/.grok/auth.json

# Extract from remote host via SSH
./grok-auth-extract.py user@host:~/.grok/auth.json
```

The script writes directly to `/root/.cli-proxy-api/` — CPA picks it up automatically.

## Deploy

This is a single-file static app:

```bash
python3 -m http.server 8000
# open http://127.0.0.1:8000
```

Any static host works. The live deployment at [grok.raclaw.ru](https://grok.raclaw.ru) is served by Caddy.

## Related

- [codex-auth-converter](https://github.com/Rast53/codex-auth-converter) — same idea, for OpenAI Codex → CLIProxyAPI
- [CLIProxyAPI](https://github.com/router-for-me/CLIProxyAPI) — multi-account AI API proxy with Grok support

## License

MIT
