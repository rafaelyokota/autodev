"""Webhooks para notificação quando tarefas terminam."""
import os
import json
import urllib.request


def notify(message: str, status: str = "success"):
    """Envia notificação via webhook configurado."""
    webhook_url = os.environ.get("AUTODEV_WEBHOOK_URL", "")
    if not webhook_url:
        return

    payload = _build_payload(message, status, webhook_url)
    try:
        req = urllib.request.Request(
            webhook_url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=5)
    except Exception:
        pass


def _build_payload(message: str, status: str, url: str) -> dict:
    """Constrói payload compatível com Slack ou Discord."""
    icon = "✅" if status == "success" else "❌"
    text = f"{icon} AutoDev-CLI: {message}"

    if "discord" in url:
        return {"content": text}
    # Slack format
    return {"text": text}
