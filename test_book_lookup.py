import base64
import hashlib
import hmac
import json
import os
import unittest
import tempfile
from unittest.mock import patch

import agent.platforms.line.app as webhook
from agent.features import book_lookup
from agent.features.book_lookup import lookup

app = webhook.app


class BookTests(unittest.TestCase):
    def test_matching(self):
        rows = [["甲乙"], ["Book", "Page", "other"], ["222","28","甲乙丙","private"],
                ["246","51","甲乙丁"], ["249","65","甲乙丁"], ["249","65","甲乙丁"], []]
        self.assertEqual(lookup(rows, "甲乙"), [("甲乙丙","222","28"),("甲乙丁","246","51"),("甲乙丁","249","65")])
        self.assertEqual(lookup(rows, "無"), "查無符合的資料。")
        with self.assertRaises(ValueError):
            lookup([], "甲")

    @patch.dict(os.environ, LINE_CHANNEL_SECRET="dummy", BOOK_GROUP_IDS="G",
                BOOK_USER_IDS="owner", BOOK_SHEET_TAB="test")
    @patch.object(webhook, "reply_to_line")
    @patch.object(book_lookup, "read_rows")
    @patch("agent.features.book_images.Path", side_effect=FileNotFoundError)
    def test_callback(self, _missing, read, reply):
        read.return_value = [["Book","Page","Name"],["1","2","甲乙","private"]]
        def send(text, group="G", signature=True, kind="group", user="other", location=False):
            body = json.dumps({"events":[{"type":"message","source":{"type":kind,"groupId":group,"userId":user},
                "message":{"type":"location","latitude":25,"longitude":121} if location else {"type":"text","text":text},"replyToken":"T"}]}).encode()
            sig = base64.b64encode(hmac.new(b"dummy", body, hashlib.sha256).digest()).decode()
            return app.test_client().post("/callback", data=body, content_type="application/json",
                headers={"X-Line-Signature":sig if signature else "bad"}).status_code
        self.assertEqual(send("查詢尺寸 甲", signature=False),401)
        send("查詢尺寸 甲","X")
        send("查詢尺寸 甲",kind="user")
        send("聊天")
        send("查詢 甲")
        send("測試查詢 甲")
        send("課程")
        send("重登")
        self.assertEqual({rule.rule for rule in app.url_map.iter_rules() if rule.endpoint != "static"},
                         {"/healthz", "/callback", "/images/<key>.png"})
        self.assertEqual(app.test_client().get("/healthz").status_code, 200)
        reply.assert_not_called()
        with patch.object(webhook, "send_line_response") as respond:
            send("幫助")
            self.assertIn("查詢尺寸", respond.call_args.args[2])
            self.assertNotIn("天氣", respond.call_args.args[2])
            respond.reset_mock()
            for kind in ("group", "user"):
                send("天氣", kind=kind)
                send("天氣 台北", kind=kind)
                send("", kind=kind, location=True)
            respond.assert_not_called()
        for text in ("查詢尺寸", "查詢尺寸可以用了", "查詢尺寸\n空一格再名字",
                     "查詢尺寸：甲", "查詢尺寸 甲\n其他", "查詢尺寸 甲 其他"):
            send(text)
            send(text, kind="user", user="owner")
        reply.assert_not_called()
        read.assert_not_called()
        self.assertEqual(send("查詢尺寸 甲"),200)
        self.assertEqual(reply.call_args.args[1],[{"type":"text","text":"甲乙\n第 1 冊　第 2 頁"}])
        send("查詢尺寸 甲", kind="user", user="owner")
        send("查詢尺寸 甲", group="X", user="owner")
        self.assertEqual(read.call_count, 2)
        self.assertEqual(reply.call_count, 2)
        group = "C" + "a" * 32
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, AGENT_DATA_DIR=tmp, LINE_NOTIFY_USER_ID="owner"):
            send("啟用書頁查詢", group)
            send("查詢尺寸 甲", group)
            self.assertEqual(read.call_count, 2)
            send("啟用書頁查詢", group, user="owner")
            send("查詢尺寸 甲", group)
            send("停用書頁查詢", group, user="owner")
            send("查詢尺寸 甲", group)
            self.assertEqual(read.call_count, 3)
        send("查詢尺寸　甲 #2")
        self.assertIn("這一批", reply.call_args.args[1][0]["text"])
        read.side_effect = TimeoutError()
        send("查詢尺寸 甲")
        self.assertIn("無法讀取",reply.call_args.args[1][0]["text"])
