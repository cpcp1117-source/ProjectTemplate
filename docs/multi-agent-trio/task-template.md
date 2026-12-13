---
id: T000
agent: codex            # codex | agy | claude
domain: system          # system | game | video
allow:
  - src/**
deny:
  - tests/integration/**
  - tests/e2e/**
---

# 目標
一兩句話說明要達成什麼。

# 背景與依據
- 規格：`specs/<name>.md`（Antigravity 測試任務必填）
- 相關檔案：

# 具體工作
1.
2.

# 驗收標準
- [ ]
- [ ]

# 回報
完成後寫入 `reports/T000.md`：做了什麼、改了哪些檔、未解決事項。

# 注意
只能修改 `allow` 內的路徑；遇到範圍外的問題請寫進回報，不要自行處理。
