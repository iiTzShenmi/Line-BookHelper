import os
import csv
from .book_images import PAGE_SIZE, messages
import io
import re
from pathlib import Path
import requests
from urllib.parse import quote

import google.auth
from google.auth.transport.requests import AuthorizedSession


def read_rows():
    sheet_id = os.environ["BOOK_SPREADSHEET_ID"].strip()
    if os.getenv("BOOK_PUBLIC_GID"):
        response = requests.get(
            f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq",
            params={"gid": int(os.environ["BOOK_PUBLIC_GID"]), "range": "A2:C",
                    "tqx": "out:csv", "headers": 0, "tq": "select A,B,C where C is not null"},
            timeout=12,
        )
        response.raise_for_status()
        if not response.headers.get("Content-Type", "").startswith("text/csv"):
            raise ValueError("Sheet unavailable")
        return [["Book", "Page"], *csv.reader(io.StringIO(response.content.decode("utf-8-sig")))]
    tab = os.environ["BOOK_SHEET_TAB"].replace("'", "''")
    area = quote(f"'{tab}'!A:C", safe="")
    credentials, _ = google.auth.default(
        scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]
    )
    with AuthorizedSession(credentials) as session:
        response = session.get(
            f"https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values/{area}",
            timeout=8,
        )
        response.raise_for_status()
        return response.json()["values"]


def lookup(rows, name):
    for index, row in enumerate(rows):
        if [str(x).strip().lower() for x in row[:2]] == ["book", "page"]:
            break
    else:
        raise ValueError("Missing Book/Page header")

    pairs = {}
    for row in rows[index + 1:]:
        if len(row) < 3 or name not in str(row[2]):
            continue
        book, page = (str(value).strip() for value in row[:2])
        if book and page:
            pairs[(str(row[2]).strip(), book, page)] = None
    if not pairs:
        return "查無符合的資料。"
    return list(pairs)


def book_command(source, text, logger):
    text = text.strip()
    manage = text in ("啟用書頁查詢", "停用書頁查詢")
    query = re.fullmatch(r"查詢尺寸[ 　]+([^\s#:：]{1,80})(?: #([1-9][0-9]{0,5}))?", text)
    if not manage and not query:
        return None
    if not isinstance(source, dict):
        return ""
    users = {s.strip() for s in os.getenv("BOOK_USER_IDS", "").split(",") if s.strip()}
    groups = {s.strip() for s in os.getenv("BOOK_GROUP_IDS", "").split(",") if s.strip()}
    kind = source.get("type")
    group = source.get("groupId", "")
    if kind == "group" and re.fullmatch(r"C[0-9a-fA-F]{32}", group or ""):
        marker = Path(os.getenv("AGENT_DATA_DIR") or "data") / "book_groups" / group
        if manage:
            if not source.get("userId") or source["userId"] != os.getenv("LINE_NOTIFY_USER_ID"):
                return ""
            try:
                if text == "啟用書頁查詢":
                    marker.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    marker.touch(mode=0o600)
                    return "本群組已啟用書頁查詢。請輸入「查詢尺寸 姓名」。"
                if group in groups:
                    return "此群組由伺服器設定授權，請由管理員移除。"
                marker.unlink(missing_ok=True)
                return "本群組已停用書頁查詢。"
            except OSError:
                return "無法更新群組設定。"
        if marker.is_file():
            groups.add(group)
    if manage or kind not in ("user", "group"):
        return ""
    if (kind == "user" and source.get("userId") not in users) or (
        kind == "group" and group not in groups):
        return ""
    name, page = query.groups()
    if not os.getenv("BOOK_SHEET_TAB"):
        return "查詢服務已連線，試算表尚未設定完成。"
    try:
        start = (int(page or 1) - 1) * PAGE_SIZE
        records = lookup(read_rows(), name)
        return records if isinstance(records, str) else messages(records, name, start, logger)
    except Exception as exc:
        logger.warning("book_lookup_failed error=%s", type(exc).__name__)
        return "目前無法讀取資料，請稍後再試。"
