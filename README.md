# Line-BookHelper

LINE 群組輸入「測試查詢 姓名」可查詢 Book 和 Page。詳見[試算表與群組設定](docs/book_lookup.md)。

## 本機啟動

1. 執行 `python -m venv venv`，啟用虛擬環境後執行 `python -m pip install -r requirements.txt`。
2. 在本機 .env 設定 LINE_CHANNEL_SECRET、LINE_CHANNEL_ACCESS_TOKEN 和書頁查詢所需的環境變數。
3. 執行 `python app.py`。預設連接埠為 5000，健康檢查使用 GET /healthz，LINE Webhook 使用 HTTPS POST /callback。
4. 執行 `python -m unittest test_book_lookup` 檢查簽章、群組限制與查詢。

「幫助」、help 和 homevault 都能顯示指令。支援「天氣 台北」和位置訊息。chksys 用於 Linux 主機狀態查詢，可指定 LINE_NOTIFY_USER_ID。
scripts/line_rich_menu.py 會透過 LINE API 更換預設圖文選單，僅在要正式更新時執行。

## Temporary Public Tunnel

This project can run a Cloudflare quick tunnel as a user service for testing.

Install and start:

```bash
systemctl --user enable --now cloudflared-tunnel.service
systemctl --user enable --now cloudflared-watchdog.service
```

Useful checks:

```bash
systemctl --user status cloudflared-tunnel.service
systemctl --user status cloudflared-watchdog.service
journalctl --user -u cloudflared-tunnel.service -f
journalctl --user -u cloudflared-watchdog.service -f
cat /home/eason/server/data/cloudflared/current_url
```

Important:

- `PUBLIC_BASE_URL=auto` lets the app read the current tunnel URL from `data/cloudflared/current_url`
- the watchdog sends LINE alerts when the tunnel goes down or recovers
- quick tunnel URLs can change after restart

If you want these user services to stay up even when you are not actively logged in, enable linger once:

```bash
sudo loginctl enable-linger eason
```

You can verify it with:

```bash
loginctl show-user eason | grep Linger
```
