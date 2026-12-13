# 領域規範：遊戲製作

| 階段 | Claude | Codex | Antigravity |
|---|---|---|---|
| 設計 | 主導：玩法設計文件（GDD）、系統拆解寫入 `specs/` | — | 同類遊戲研究、劇情／世界觀發想、素材需求清單（`research/`） |
| 實作 | 審查 | 主導：遊戲邏輯、工具腳本、存檔與資料結構（`src/`） | — |
| 測試 | 執行所有測試與遊戲、輸出存 `reports/`、驗收判定 | 隨功能的單元測試 | 依 GDD 寫玩法測試、數值平衡驗證、異常操作與存檔損毀等邊界案例（`tests/`，只寫不執行）；依 Claude 提供的輸出寫缺陷報告 |
| 素材 | 驗收、把生成圖從 Antigravity 的目錄搬進 `assets/generated/`、決定是否採用 | 負責素材匯入與管線腳本 | 生成**圖像**（音訊目前沒有生成工具），回報實際儲存路徑；細節與限制見 `video.md`「素材生成能力與流程」 |

## 任務單 allow / deny 預設
- Antigravity 素材生成：allow `assets/generated/**`；deny 其餘全部
- 其餘同 `system-dev.md`

## 驗收
- 數值與規則以 GDD 為準；GDD 未涵蓋的行為，測試者回報給 Claude，不自行定義。
- 生成素材由 Claude 驗收，通過後才由 Codex 匯入遊戲專案。
