# 派發任務給 codex 或 antigravity (agy)
# 用法: .\scripts\dispatch.ps1 -Task tasks\T001.md [-Worktree]
# 任務單 front matter 的 agent 欄位決定由誰執行。
param(
    [Parameter(Mandatory = $true)][string]$Task,
    [switch]$Worktree,          # 在獨立 git worktree 執行（會改檔的任務建議使用）
    [int]$TimeoutSec = 1800
)
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path (git rev-parse --show-toplevel)).Path
$taskPath = (Resolve-Path $Task).Path
$text = Get-Content $taskPath -Raw -Encoding UTF8
if ($text -notmatch '(?m)^id:\s*(\S+)') { throw '任務單缺少 id' }
$id = $Matches[1]
if ($text -notmatch '(?m)^agent:\s*(\w+)') { throw '任務單缺少 agent' }
$agent = $Matches[1]

$workdir = $repo
if ($Worktree) {
    $workdir = Join-Path (Split-Path $repo -Parent) ("wt-" + $id)
    git -C $repo worktree add -b "task/$id" $workdir | Out-Null
    # 任務單在 worktree 內也要看得到
    $dest = Join-Path $workdir $taskPath.Substring($repo.Length).TrimStart('\','/')
    New-Item -ItemType Directory -Force (Split-Path $dest) | Out-Null
    Copy-Item $taskPath $dest -Force
}

$rel = ($taskPath.Substring($repo.Length).TrimStart('\','/')) -replace '\\','/'
$prompt = "請先閱讀 AGENTS.md、docs/multi-agent-trio/README.md 與 $rel，再依任務單執行。只能修改任務單 allow 範圍內的路徑。完成後依任務單寫回報到 reports/$id.md。"
$outDir = Join-Path $repo 'reports'
New-Item -ItemType Directory -Force $outDir | Out-Null
$log = Join-Path $outDir "$id.$agent.log"

if ($agent -eq 'agy') { $prompt += ' 只使用檔案讀寫工具，不要執行任何 shell 指令（無人值守模式下會被拒絕並中止）。' }

Push-Location $workdir
try {
    switch ($agent) {
        'codex' { $ErrorActionPreference = 'Continue'; $null | codex exec -C $workdir -s workspace-write -o $log $prompt }
        'agy'   { $ErrorActionPreference = 'Continue'; agy -p $prompt --mode accept-edits --print-timeout "${TimeoutSec}s" --output-format text | Tee-Object -FilePath $log }
        default { throw "未知 agent: $agent（此腳本只派給 codex / agy）" }
    }
}
finally { Pop-Location }

Write-Host "完成。日誌: $log"
Write-Host "下一步: python scripts\trio\check_scope.py $rel --repo `"$workdir`""
