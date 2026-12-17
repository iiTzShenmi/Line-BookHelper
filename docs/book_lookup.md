# 群組查詢 Book / Page

沿用既有 LINE 的 POST /callback、LINE_CHANNEL_SECRET、LINE_CHANNEL_ACCESS_TOKEN。開啟群組加入功能並邀請機器人。安裝更新後的 requirements.txt，啟用 Google Sheets API，讓服務帳戶以檢視者身分讀取試算表。憑證放在專案外。設定執行環境或本機 .env 後重新啟動服務。

    BOOK_SPREADSHEET_ID=YOUR_SPREADSHEET_ID
    BOOK_SHEET_TAB=完整資料分頁名稱
    BOOK_GROUP_IDS=允許的群組ID
    GOOGLE_APPLICATION_CREDENTIALS=/secure/path/service-account.json

群組 ID 取自驗證過簽章的 webhook 事件 source.groupId，多組以逗號分隔。未設定時停用查詢。群組所有成員都可查詢。請勿公開憑證或完整事件。

截圖中 C1 是查詢格，第 2 列為表頭，第 3 列開始為結果。請將 BOOK_SHEET_TAB 指定為包含全部紀錄的分頁。A、B 欄標題需為 Book、Page，C 欄自標題下一列起為姓名。若該頁由輸入格篩選，請改用原始資料頁，否則僅會比對篩選後的結果。每次查詢唯讀取得 A:C，不修改 C1。

測試查詢 王小 → 比對姓名包含「王小」的列，依原順序列出不重複的 Book / Page，最多 50 組。上線前用授權群組及非授權群組各測一次。

本機測試使用 python -m unittest test_book_lookup，模擬試算表與 LINE 回覆。
