# 特典整理屏蔽開關 (`BonusShield`)

MoviePilot v3 插件，用於一鍵管理「系統設定 → 整理屏蔽詞（`TransferExcludeWords`）」，自動略過 BDRip 合集常見的特典、選單、Logo、無字幕片頭／片尾與預告片檔案，防止特典誤判成正片集數而覆蓋媒體庫檔案或產生大量整理失敗紀錄。

## 功能特色

- **一鍵總開關**：停用插件或關閉開關時，僅移除本插件管理的規則；開啟時立即同步寫入 `TransferExcludeWords`。
- **12 類預設特典／樣片獨立開關**（預設全開，採用路徑／檔名邊界精準比對，不會誤傷含有 `SP` 字樣的特別篇正片，也不影響 `South Park - ... Movie Trailer.mkv` 這類標題正片）：
  - BDRip 方括號標籤（8 類）：`[SP]`、`[Menu]`、`[Logo]`、`[NCOP]`、`[NCED]`、`[PV]`、`[CM]`、`[Trailer]`
  - `Sample`／`Samples` 樣片資料夾與樣片檔
  - `Extras`／`Bonus`／`Interviews`／`Special Disc`／`Featurettes`／`Deleted Scenes`／`Behind The Scenes` 特典資料夾
  - 無括號獨立詞 `NCOP`／`NCED`
  - `SP.` 開頭短片（如 `SP.Crominion.mkv`）與無括號獨立詞 `.Trailer.`／`.PV.`
- **Fail-Safe 自動關停與回滾保護**：寫入失敗、發生異常或寫入後回讀驗證不符時，自動關閉總開關並持久化、嘗試回滾原規則，並於狀態頁頂部顯示紅色錯誤警報。
- **完整保留手動規則**：不會覆寫或清除使用者自己在 MoviePilot 系統設定加入的既有屏蔽詞。
- **支援自訂額外正則規則**：可在插件設定多行輸入自訂屏蔽詞，並自動驗證正則語法有效性。
- **不影響下載與做種**：qBittorrent 等下載器原檔保持不變，僅控制 MoviePilot 整理時略過特典檔。

## 注意事項

- 卸載插件前請先關閉總開關並儲存；插件停機／重載時不會清除規則，直接卸載會讓已寫入的屏蔽詞保留在「設定 → 整理 → 整理屏蔽詞」，需手動刪除。
