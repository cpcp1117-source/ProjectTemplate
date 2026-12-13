# 領域規範：影片生成

| 階段 | Claude | Codex | Antigravity |
|---|---|---|---|
| 企劃 | 主導：腳本、分鏡規格寫入 `specs/` | — | 題材與風格研究、腳本草稿、鏡頭與提示詞草案（`research/`） |
| 生成 | 驗收 | — | **主導**：用內建模型依分鏡生成影片／圖像／音訊素材，輸出到 `assets/generated/<專案>/` |
| 後製 | 審查 | 主導：剪輯、合成、字幕、批次處理的自動化腳本（`src/`） | — |
| 品質檢查 | 驗收判定 | — | 對照分鏡規格檢查成品與素材，寫 `reports/` |

## 任務單 allow / deny 預設
- Antigravity 生成：allow `assets/generated/<專案>/**` `reports/**`；deny 其餘全部
- Codex 後製：allow `src/**` `assets/final/**`；deny `assets/generated/**`（只讀取，不修改原始生成素材）

## 素材生成能力與流程（2026-12-13 實測）

| 類型 | 狀態 |
|---|---|
| 圖像 | ✅ 可用（`generate_image`，Nano Banana 模型，1024x1024，輸出 JPG） |
| 影片 | ❌ Antigravity 回報沒有影片生成工具（尚未找到替代方案，需另行決定） |
| 音訊 | ❌ Antigravity 回報沒有音訊生成工具（同上） |

實測發現的限制，流程必須配合：
1. **無法指定輸出路徑與格式**：圖片固定存到 Antigravity 自己的目錄（`C:\Users\<user>\.gemini\antigravity-cli\brain\<對話id>\`），檔名自動加時間戳、格式為 JPG。它沒有 shell，無法自行搬進專案。
2. **因此由 Claude 搬運**：Antigravity 在 `reports/<id>.md` 回報實際路徑 → Claude 驗收內容 → 複製到 `assets/generated/<專案>/`，並依分鏡命名（例如 `shot03-v1.jpg`）。副檔名維持真實格式，不得只改副檔名。
3. **可能遇到暫時性錯誤**：實測第一次遇到後端 503（模型容量不足），子代理不會自動重試，同一任務重派後成功。派發失敗時先重試一次再判斷。
4. 因為生成物不會直接落在專案內，`check_scope.py` 無法檢查生成檔案本身；任務單的「只能寫入 assets/generated」靠 Claude 搬運時把關。

## 規則
- 每個生成素材要在 `reports/<id>.md` 記錄：對應分鏡編號、使用的提示詞、模型、參數。以便重現與重做。
- 不生成任務單未要求的內容；涉及真人肖像、品牌或受版權保護內容時，先回報給 Claude。
- 原始生成素材不覆寫；重做時另存新版本（`-v2`）。
