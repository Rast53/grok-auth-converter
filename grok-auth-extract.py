#!/usr/bin/env python3
"""
grok-auth-extract — Extract xAI Grok CLI OAuth session and convert to CLIProxyAPI (CPA) format.

Usage:
  # From local Grok CLI auth file
  ./grok-auth-extract.py ~/.grok/auth.json

  # From remote host via SSH
  ./grok-auth-extract.py ra@home-cachyos:~/.grok/auth.json

  # Auto-detect: tries local, then common SSH hosts
  ./grok-auth-extract.py

Output:
  - Prints account info (email, expiry)
  - Writes CPA auth file to /root/.cli-proxy-api/xai-{email}.json
  - CPA auto-discovers the file (no restart needed)

Requirements: python3, ssh (for remote mode)
"""

import json
import ast
import os
import sys
import subprocess
from datetime import datetime, timezone
from pathlib import Path

CPA_DIR = "/root/.cli-proxy-api"
PROXY_URL = "http://89.127.199.57:8888"
TOKEN_ENDPOINT = "https://auth.x.ai/oauth2/token"
BASE_URL = "https://api.x.ai/v1"

# Known home PC SSH targets (tried in auto-detect mode)
SSH_TARGETS = [
    "ra@100.95.68.6:~/.grok/auth.json",
    "ra@100.124.178.34:~/.grok/auth.json",
]


def parse_grok_auth(raw_content: str) -> dict:
    """Parse Grok CLI auth.json into a flat dict."""
    data = json.loads(raw_content)
    
    # Grok CLI stores one key per auth server. Get the first value.
    for _, v in data.items():
        if isinstance(v, str) and v.startswith("{"):
            val = ast.literal_eval(v)
        else:
            val = v
        return {
            "key": val.get("key", ""),
            "refresh_token": val.get("refresh_token", ""),
            "email": val.get("email", ""),
            "user_id": val.get("user_id", ""),
            "expires_at": val.get("expires_at", ""),
            "oidc_issuer": val.get("oidc_issuer", ""),
            "oidc_client_id": val.get("oidc_client_id", ""),
        }
    
    raise ValueError("No auth entries found in Grok auth.json")


def convert_to_cpa(grok_auth: dict) -> dict:
    """Convert parsed Grok auth to CPA format."""
    access_token = grok_auth["key"]
    refresh_token = grok_auth["refresh_token"]
    email = grok_auth["email"]
    user_id = grok_auth["user_id"]
    
    # Parse expiry
    expires_str = grok_auth["expires_at"].replace("Z", "+00:00")
    try:
        expires_at = datetime.fromisoformat(expires_str)
    except ValueError:
        # Try with nanosecond truncation
        expires_at = datetime.fromisoformat(expires_str.split(".")[0] + "+00:00")
    
    now = datetime.now(timezone.utc)
    expires_in = max(0, int((expires_at - now).total_seconds()))
    
    return {
        "type": "xai",
        "auth_kind": "oauth",
        "email": email,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "id_token": access_token,  # Grok CLI doesn't store id_token separately; CPA will refresh it
        "sub": user_id,
        "token_endpoint": TOKEN_ENDPOINT,
        "token_type": "Bearer",
        "base_url": BASE_URL,
        "proxy_url": PROXY_URL,
        "expired": expires_at.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "expires_in": expires_in,
        "last_refresh": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "disabled": False,
    }


def fetch_remote(ssh_path: str) -> str:
    """Fetch auth.json from remote host via SSH."""
    # ssh_path format: user@host:path
    if ":" not in ssh_path:
        raise ValueError(f"Invalid SSH path: {ssh_path} (expected user@host:path)")
    
    host, path = ssh_path.split(":", 1)
    result = subprocess.run(
        ["ssh", "-o", "ConnectTimeout=5", host, f"cat {path}"],
        capture_output=True, text=True, timeout=15
    )
    if result.returncode != 0:
        raise RuntimeError(f"SSH failed: {result.stderr.strip()}")
    return result.stdout


def main():
    source = None
    
    if len(sys.argv) > 1:
        source = sys.argv[1]
    else:
        # Auto-detect: try local first
        local_path = os.path.expanduser("~/.grok/auth.json")
        if os.path.exists(local_path):
            source = local_path
        else:
            # Try SSH targets
            for target in SSH_TARGETS:
                try:
                    print(f"Trying {target}...")
                    fetch_remote(target)
                    source = target
                    break
                except Exception:
                    continue
    
    if not source:
        print("ERROR: No Grok auth.json found.")
        print("Usage: grok-auth-extract.py [~/.grok/auth.json | user@host:~/.grok/auth.json]")
        sys.exit(1)
    
    # Fetch content
    if ":" in source and "@" in source.split(":")[0]:
        print(f"Fetching from remote: {source}")
        raw = fetch_remote(source)
        label = source.split("/")[-1] if "/" in source else "remote"
    else:
        print(f"Reading local: {source}")
        with open(source) as f:
            raw = f.read()
    
    # Parse and convert
    grok_auth = parse_grok_auth(raw)
    cpa_auth = convert_to_cpa(grok_auth)
    
    email = grok_auth["email"]
    expires = grok_auth["expires_at"]
    hours_left = cpa_auth["expires_in"] // 3600
    mins_left = (cpa_auth["expires_in"] % 3600) // 60
    
    print(f"\n{'='*50}")
    print(f"  Email:    {email}")
    print(f"  Sub:      {grok_auth['user_id']}")
    print(f"  Expires:  {expires}")
    print(f"  TTL:      {hours_left}h {mins_left}m")
    print(f"  Refresh:  {len(grok_auth['refresh_token'])} chars ✓" if grok_auth['refresh_token'] else "  Refresh:  MISSING ✗")
    print(f"{'='*50}")
    
    # Write CPA file
    safe_email = email.replace("@", "-").replace(".", "-")
    out_path = os.path.join(CPA_DIR, f"xai-{safe_email}.json")
    
    os.makedirs(CPA_DIR, exist_ok=True)
    with open(out_path, "w") as f:
        json.dump(cpa_auth, f, indent=2)
    os.chmod(out_path, 0o600)
    
    print(f"\n✓ Written: {out_path}")
    print(f"  CPA will auto-discover within ~60 seconds.")
    print(f"  Check: tail -f {CPA_DIR}/logs/main.log | grep 'auth file changed'")


if __name__ == "__main__":
    main()
