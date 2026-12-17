import os
from urllib.parse import quote

import google.auth
from google.auth.transport.requests import AuthorizedSession


def read_rows():
    sheet_id = os.environ["BOOK_SPREADSHEET_ID"].strip()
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
            pairs[(book, page)] = None
    if not pairs:
        return "查無符合的資料。"
    lines = ["Book / Page"]
    for book, page in pairs:
        if len(lines) > 50:
            lines.append(f"共 {len(pairs)} 筆，僅列前 50 筆，請輸入更完整的姓名。")
            break
        lines.append(f"{book} / {page}")
    return "\n".join(lines)


def book_command(source, text, logger):
    text = text.strip()
    if not text.startswith("測試查詢"):
        return None
    allowed = {s.strip() for s in os.getenv("BOOK_GROUP_IDS", "").split(",") if s.strip()}
    if not isinstance(source, dict) or source.get("type") != "group" or source.get("groupId") not in allowed:
        return ""
    name = text[len("測試查詢"):].lstrip(" ：:").strip()
    if not name:
        return "請輸入「測試查詢 姓名」。"
    try:
        return lookup(read_rows(), name)
    except Exception as exc:
        logger.warning("book_lookup_failed error=%s", type(exc).__name__)
        return "目前無法讀取資料，請稍後再試。"
