# 群組查詢 Book / Page

沿用既有 LINE 的 POST /callback、LINE_CHANNEL_SECRET、LINE_CHANNEL_ACCESS_TOKEN。開啟群組加入功能並邀請機器人。安裝更新後的 requirements.txt，啟用 Google Sheets API，讓服務帳戶以檢視者身分讀取試算表。憑證放在專案外。設定執行環境或本機 .env 後重新啟動服務。

    BOOK_SPREADSHEET_ID=YOUR_SPREADSHEET_ID
    BOOK_SHEET_TAB=完整資料分頁名稱
    BOOK_GROUP_IDS=允許的群組ID
    GOOGLE_APPLICATION_CREDENTIALS=/secure/path/service-account.json

私訊由 BOOK_USER_IDS 指定允許的 LINE 使用者 ID，多位以逗號分隔。LINE_NOTIFY_USER_ID 可在目標群組輸入「啟用書頁查詢」或「停用書頁查詢」，授權記錄保存在 data/book_groups。靜態群組名單優先。

群組 ID 取自驗證過簽章的 webhook 事件 source.groupId，多組以逗號分隔。未授權群組無法查詢。群組所有成員都可查詢。請勿公開憑證或完整事件。

截圖中 C1 是查詢格，第 2 列為表頭，第 3 列開始為結果。請將 BOOK_SHEET_TAB 指定為包含全部紀錄的分頁。A、B 欄標題需為 Book、Page，C 欄自標題下一列起為姓名。若該頁由輸入格篩選，請改用原始資料頁，否則僅會比對篩選後的結果。每次查詢唯讀取得 A:C，不修改 C1。

查詢尺寸 王小 → 比對姓名包含「王小」的列，依原順序顯示 Book、Page 和姓名，每張最多 16 筆，可按「下一張」翻頁。上線前用授權群組及非授權群組各測一次。

若設定 BOOK_PUBLIC_GID，會改用可匿名讀取的 Google Sheets 分頁，自第 2 列讀取 A:C。若資料含個資，建議使用服務帳戶並取消匿名存取，移除 BOOK_PUBLIC_GID 後重啟。

本機測試使用 python -m unittest test_book_lookup，模擬試算表與 LINE 回覆。

查詢圖片含姓名，請將 data/book_images 設為服務專用的持久化目錄，所有工作程序須共用，勿公開整個目錄。持有連結者可在產生後 24 小時內讀取圖片。過期圖片於再次存取或產生新圖片時清除。若儲存失敗或已達 512 MiB 容量限制，改回文字。測試使用 python -m unittest test_book_lookup test_book_images。
