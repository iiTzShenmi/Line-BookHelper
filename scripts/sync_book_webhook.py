"""Update only the webhook previously managed by this deployment."""
import re
from pathlib import Path

import requests

from agent.config import line_channel_access_token


def main():
    state = Path("data/managed_endpoint")
    url = Path.home().joinpath("xe3/data/cloudflared/current_url").read_text().strip()
    if not re.fullmatch(r"https://[a-z0-9-]+\.trycloudflare\.com", url):
        raise ValueError("Unexpected tunnel host")
    target = url + "/bookhelper/callback"
    expected = state.read_text().strip()
    if target == expected:
        return
    api = "https://api.line.me/v2/bot/channel/webhook/"
    headers = {"Authorization": "Bearer " + line_channel_access_token()}

    def current():
        r = requests.get(api + "endpoint", headers=headers, timeout=10)
        r.raise_for_status()
        return r.json()["endpoint"]

    if current() != expected:
        raise RuntimeError("Webhook was changed externally")
    if requests.get(url + "/healthz", timeout=8).text != "ok":
        raise RuntimeError("Unhealthy tunnel")
    payload = {"endpoint": target}
    check = requests.post(api + "test", headers=headers, json=payload, timeout=15)
    check.raise_for_status()
    if not check.json()["success"] or current() != expected:
        raise RuntimeError("Webhook verification failed")
    r = requests.put(api + "endpoint", headers=headers, json=payload, timeout=12)
    r.raise_for_status()
    if current() != target:
        raise RuntimeError("Webhook change not confirmed")
    state.write_text(target)


if __name__ == "__main__":
    main()
