import base64
import hashlib
import hmac
import json
import os
import unittest
from unittest.mock import patch

import agent.platforms.line.app as webhook
from agent.features import book_lookup
from agent.features.book_lookup import lookup

app = webhook.app


class BookTests(unittest.TestCase):
    def test_matching(self):
        rows = [["甲乙"], ["Book", "Page", "other"], ["222","28","甲乙丙","private"],
                ["246","51","甲乙丁"], ["249","65","甲乙丁"], ["249","65","甲乙丁"], []]
        self.assertEqual(lookup(rows, "甲乙"), "Book / Page\n222 / 28\n246 / 51\n249 / 65")
        self.assertEqual(lookup(rows, "無"), "查無符合的資料。")
        with self.assertRaises(ValueError):
            lookup([], "甲")

    @patch.dict(os.environ, LINE_CHANNEL_SECRET="dummy", BOOK_GROUP_IDS="G")
    @patch.object(webhook, "reply_to_line")
    @patch.object(book_lookup, "read_rows")
    def test_callback(self, read, reply):
        read.return_value = [["Book","Page","Name"],["1","2","甲乙","private"]]
        def send(text, group="G", signature=True, kind="group"):
            body = json.dumps({"events":[{"type":"message","source":{"type":kind,"groupId":group},
                "message":{"type":"text","text":text},"replyToken":"T"}]}).encode()
            sig = base64.b64encode(hmac.new(b"dummy", body, hashlib.sha256).digest()).decode()
            return app.test_client().post("/callback", data=body, content_type="application/json",
                headers={"X-Line-Signature":sig if signature else "bad"}).status_code
        self.assertEqual(send("測試查詢 甲", signature=False),401)
        send("測試查詢 甲","X")
        send("測試查詢 甲",kind="user")
        send("聊天")
        send("課程")
        send("重登")
        self.assertEqual({rule.rule for rule in app.url_map.iter_rules() if rule.endpoint != "static"},
                         {"/healthz", "/callback"})
        self.assertEqual(app.test_client().get("/healthz").status_code, 200)
        reply.assert_not_called()
        with patch.object(webhook, "send_line_response") as respond:
            send("幫助")
            self.assertIn("測試查詢", respond.call_args.args[2])
            with patch.object(webhook, "handle_city_weather", return_value="晴"):
                send("天氣 台北")
                self.assertEqual(respond.call_args.args[2], "晴")
        send("測試查詢")
        read.assert_not_called()
        self.assertEqual(send("測試查詢 甲"),200)
        self.assertEqual(reply.call_args.args[1],[{"type":"text","text":"Book / Page\n1 / 2"}])
        read.side_effect = TimeoutError()
        send("測試查詢：甲")
        self.assertIn("無法讀取",reply.call_args.args[1][0]["text"])
