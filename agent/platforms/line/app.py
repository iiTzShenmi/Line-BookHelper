import logging
import json
import os
import shutil
import subprocess

from flask import Flask, request

from agent.config import (
    auto_reload_enabled,
    cloudflared_url_file,
    line_notify_user_id,
    port,
    tunnel_watchdog_state_file,
)
from agent.features.book_lookup import book_command
from agent.features.weather import handle_city_weather, handle_location_weather
from agent.platforms.line.messaging import (
    push_to_line,
    reply_to_line,
    send_line_response,
    verify_signature,
)


app = Flask(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


def _systemctl_state(unit_name, user=False):
    cmd = ["systemctl"]
    if user:
        cmd.append("--user")
    cmd.extend(["is-active", unit_name])
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=8, check=False)
    except Exception as exc:  # pragma: no cover
        return f"error:{exc}"
    state = (result.stdout or result.stderr or "").strip()
    return state or f"exit:{result.returncode}"


def _process_active(pattern):
    try:
        result = subprocess.run(
            ["pgrep", "-f", pattern],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except Exception:  # pragma: no cover
        return False
    return result.returncode == 0 and bool((result.stdout or "").strip())


def _read_watchdog_state():
    path = tunnel_watchdog_state_file()
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _tunnel_status_summary():
    url_path = cloudflared_url_file()
    url = ""
    if url_path.exists():
        try:
            url = url_path.read_text(encoding="utf-8").strip()
        except OSError:
            url = ""
    active = _process_active("cloudflared tunnel --url")
    if active and url:
        return f"active ({url})"
    if active:
        return "active (等待公開網址)"
    return "inactive"


def _watchdog_status_summary():
    active = _process_active("scripts/tunnel_watchdog.py")
    state = _read_watchdog_state() or {}
    healthy = state.get("healthy")
    detail = str(state.get("detail") or "").strip()
    if active and healthy is True:
        return f"active (healthy)"
    if active and healthy is False:
        return f"active (unhealthy: {detail})" if detail else "active (unhealthy)"
    if active:
        return "active"
    if healthy is True:
        return "inactive (last seen healthy)"
    if healthy is False:
        return f"inactive (last seen unhealthy: {detail})" if detail else "inactive (last seen unhealthy)"
    return "inactive"


def _memory_summary():
    total_kb = None
    avail_kb = None
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("MemTotal:"):
                    total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail_kb = int(line.split()[1])
    except OSError:
        return "記憶體：unknown"

    if not total_kb or avail_kb is None:
        return "記憶體：unknown"

    used_kb = max(0, total_kb - avail_kb)
    used_gb = used_kb / 1024 / 1024
    total_gb = total_kb / 1024 / 1024
    percent = (used_kb / total_kb) * 100 if total_kb else 0
    return f"記憶體：{used_gb:.1f}/{total_gb:.1f} GB ({percent:.0f}%)"


def _disk_summary():
    usage = shutil.disk_usage("/")
    used_gb = (usage.total - usage.free) / 1024 / 1024 / 1024
    total_gb = usage.total / 1024 / 1024 / 1024
    percent = ((usage.total - usage.free) / usage.total) * 100 if usage.total else 0
    return f"磁碟：{used_gb:.1f}/{total_gb:.1f} GB ({percent:.0f}%)"


def _uptime_summary():
    try:
        with open("/proc/uptime", "r", encoding="utf-8") as handle:
            seconds = int(float(handle.read().split()[0]))
    except OSError:
        return "開機時間：unknown"
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, _ = divmod(remainder, 60)
    if days:
        return f"開機時間：{days}d {hours}h {minutes}m"
    return f"開機時間：{hours}h {minutes}m"


def _load_summary():
    load1, load5, load15 = os.getloadavg()
    cores = os.cpu_count() or 1
    ratio = load1 / cores if cores else load1
    if ratio < 0.5:
        level = "輕"
    elif ratio < 1.0:
        level = "中"
    else:
        level = "高"
    return f"系統負載：{load1:.2f} / {load5:.2f} / {load15:.2f}（1/5/15 分鐘，{cores} 核心，{level}）"


def _build_chksys_report():
    return (
        "🛠️ 系統檢查\n"
        f"主服務：{_systemctl_state('multi-task-agent.service')}\n"
        f"Tunnel：{_tunnel_status_summary()}\n"
        f"Watchdog：{_watchdog_status_summary()}\n"
        f"{_load_summary()}\n"
        f"{_memory_summary()}\n"
        f"{_disk_summary()}\n"
        f"{_uptime_summary()}"
    )


def _handle_chksys(reply_token, line_user_id):
    report = _build_chksys_report()
    target_user = line_notify_user_id() or line_user_id
    pushed = push_to_line(target_user, report, logger)
    ack = "🛠️ 系統狀態已傳送。" if pushed else "⚠️ 系統狀態查詢完成，但推播失敗，請檢查 LINE_NOTIFY_USER_ID。"
    if reply_token:
        send_line_response(reply_token, line_user_id, ack, logger)
    elif line_user_id:
        push_to_line(line_user_id, ack, logger)


def _handle_weather_text(text, reply_token, line_user_id):
    parts = text[2:].strip()
    if parts:
        reply = handle_city_weather(parts, logger)
    else:
        reply = handle_location_weather(None, logger)
    if reply_token:
        send_line_response(reply_token, line_user_id, reply, logger)
    else:
        logger.warning("skip_reply reason=missing_reply_token message_type=text")


def _handle_help(reply_token, line_user_id):
    reply = "支援指令：\n測試查詢 姓名（限指定群組）\n天氣 台北\n天氣\nchksys"
    if reply_token:
        send_line_response(reply_token, line_user_id, reply, logger)


@app.route("/callback", methods=["POST"])
def callback():
    if not verify_signature(request, logger):
        return "Unauthorized", 401

    data = request.get_json(silent=True) or {}
    events = data.get("events")
    if not isinstance(events, list):
        logger.warning("invalid_callback_payload reason=missing_events_field")
        return "Bad Request", 400

    for event in events:
        if not isinstance(event, dict):
            logger.warning("invalid_event_payload reason=event_not_dict")
            continue

        if event.get("type") != "message":
            continue

        reply_token = event.get("replyToken")
        source = event.get("source", {})
        line_user_id = source.get("userId") if isinstance(source, dict) else None
        message = event.get("message", {})
        if not isinstance(message, dict):
            logger.warning("invalid_message_payload reason=message_not_dict")
            continue

        message_type = message.get("type")
        if message_type == "text":
            result = book_command(source, message.get("text") or "", logger)
            if result is not None:
                if result:
                    reply_to_line(reply_token, [{"type": "text", "text": result}], logger)
                continue
            text = (message.get("text") or "").strip()
            if text.startswith("天氣"):
                _handle_weather_text(text, reply_token, line_user_id)
            elif text.lower() == "chksys":
                _handle_chksys(reply_token, line_user_id)
            elif text.lower() in {"homevault", "help", "幫助"}:
                _handle_help(reply_token, line_user_id)
            continue

        if message_type == "location":
            latitude = message.get("latitude")
            longitude = message.get("longitude")
            if latitude is None or longitude is None:
                logger.warning("invalid_location_payload reason=missing_coordinates")
                continue
            reply = handle_location_weather((latitude, longitude), logger)
            if reply_token:
                send_line_response(reply_token, line_user_id, reply, logger)
            else:
                logger.warning("skip_reply reason=missing_reply_token message_type=location")

    return "OK"


@app.route("/healthz", methods=["GET"])
def healthz():
    return "ok", 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=port(), threaded=True, use_reloader=auto_reload_enabled())
