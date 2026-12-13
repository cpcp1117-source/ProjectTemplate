# 領域規範：系統開發

| 階段 | Claude | Codex | Antigravity |
|---|---|---|---|
| 需求與架構 | 主導：需求、架構、介面規格寫入 `specs/` | — | 技術選型、函式庫／API 調查寫入 `research/`（需標來源） |
| 實作 | 審查 diff | 主導：`src/` 實作 + 隨功能的單元測試 | — |
| 測試 | **執行所有測試**、輸出存 `reports/run-<id>.txt`、驗收判定 | 單元測試（`tests/unit/`） | 依 `specs/` 寫整合／端對端／邊界／回歸測試於 `tests/integration/` `tests/e2e/`（只寫、不執行） |
| 缺陷 | 提供失敗輸出、轉成修復任務、修復後重跑 | 修復 `src/` | 讀失敗輸出與規格，寫 `reports/bug-*.md`（重現步驟、預期／實際、可能根因） |

注意：Antigravity 無 shell 權限，無法自行跑測試；測試輸出由 Claude 提供，它的分析不得憑空推測未提供的執行結果。

## 任務單 allow / deny 預設
- Codex 實作：allow `src/**` `tests/unit/**`；deny `tests/integration/**` `tests/e2e/**`
- Antigravity 測試：allow `tests/integration/**` `tests/e2e/**` `reports/**`；deny `src/**` `specs/**`
- Antigravity 研究：allow `research/**`；deny 其餘全部

## 驗收
- 規格中每條需求至少對應一個測試案例，缺陷報告需附重現步驟與預期／實際結果。
- Claude 驗收條件：測試全數通過、`check_scope.py` 無越界、diff 已審查。
