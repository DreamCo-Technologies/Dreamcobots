[CmdletBinding()]
param(
    [string]$OrgName = "DreamCo-Technologies",
    [string]$RepoName = "dreamco-media-studio",
    [string]$BranchName = "main",
    [switch]$SkipPush,
    [switch]$Public
)

$ErrorActionPreference = "Stop"
$Remote = "$OrgName/$RepoName"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

function Invoke-Checked {
    param([string]$Command, [string[]]$Arguments)
    & $Command @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed ($LASTEXITCODE): $Command $($Arguments -join ' ')"
    }
}

Write-Host "=== [1/5] Checking source and working-tree safety ===" -ForegroundColor Cyan
$Required = @(
    "pyproject.toml", ".gitignore", "README.md", ".dreamco/capability.json",
    ".github/workflows/ci.yml", "core/consent_vault.py",
    "core/checkpoint_loader.py", "core/model_runtime.py", "core/media_assembler.py",
    "engines/identity_encoder.py", "engines/image_diffusion.py",
    "engines/video_generator.py", "engines/lip_sync.py", "engines/music_composer.py",
    "training/prepare_datasets.py", "training/train_stage1.py",
    "training/train_visual_music.py"
)
$Missing = @($Required | Where-Object { -not (Test-Path $_) })
if ($Missing.Count -gt 0) {
    throw "Missing required source files; refusing to generate placeholder implementations: $($Missing -join ', ')"
}
if (Test-Path ".git") {
    $InitialStatus = @(git status --porcelain)
    if ($LASTEXITCODE -ne 0) { throw "Unable to inspect Git working tree." }
    if ($InitialStatus.Count -gt 0) {
        throw "Working tree is not clean. Commit or stash existing changes before running; nothing was staged."
    }
} else {
    $ParentRoot = (git -C $Root rev-parse --show-toplevel 2>$null)
    if ($LASTEXITCODE -eq 0 -and $ParentRoot) {
        $ParentPrefix = (git -C $Root rev-parse --show-prefix).Trim()
        if ($LASTEXITCODE -ne 0) { throw "Unable to inspect parent repository path." }
        if ($ParentPrefix) {
            $ParentStatus = @(git -C $ParentRoot status --porcelain -- $ParentPrefix)
            if ($LASTEXITCODE -ne 0) { throw "Unable to inspect parent repository working tree." }
            if ($ParentStatus.Count -gt 0) {
                throw "Media Studio has uncommitted changes in its parent repository; commit or stash them before publishing."
            }
        }
    }
}

Write-Host "=== [2/5] Creating package and local media placeholders ===" -ForegroundColor Cyan
foreach ($Dir in @("core", "engines", "training", "tests", "scripts", "docs", ".dreamco", ".github/workflows", "raw_media/voice", "raw_media/music", "raw_media/videos")) {
    New-Item -ItemType Directory -Force -Path $Dir | Out-Null
}
foreach ($Package in @("core", "engines", "training", "tests")) {
    $Marker = Join-Path $Package "__init__.py"
    if (-not (Test-Path $Marker)) { New-Item -ItemType File -Path $Marker | Out-Null }
}
foreach ($MediaDir in @("raw_media", "raw_media/voice", "raw_media/music", "raw_media/videos")) {
    $GitKeep = Join-Path $MediaDir ".gitkeep"
    if (-not (Test-Path $GitKeep)) {
        Set-Content -Path $GitKeep -Value "# Local media is ignored; store only authorized source files here."
    }
}

Write-Host "=== [3/5] Installing dependencies and running pytest ===" -ForegroundColor Cyan
$PythonCommand = Get-Command python.exe -ErrorAction SilentlyContinue
$PythonPrefix = @()
if (-not $PythonCommand) {
    $PythonCommand = Get-Command py.exe -ErrorAction SilentlyContinue
    $PythonPrefix = @("-3")
}
if (-not $PythonCommand) { throw "Python 3.10+ is required (python.exe or py.exe)." }
$PythonExe = $PythonCommand.Source
Invoke-Checked $PythonExe ($PythonPrefix + @("-c", "import sys; assert sys.version_info >= (3,10), 'Python 3.10+ required'"))

if (-not (Test-Path ".venv")) {
    Invoke-Checked $PythonExe ($PythonPrefix + @("-m", "venv", ".venv"))
}
$VenvPython = Join-Path $Root ".venv/Scripts/python.exe"
if (-not (Test-Path $VenvPython)) { throw "Virtual environment Python is missing: $VenvPython" }

Invoke-Checked $VenvPython @("-m", "pip", "install", "--upgrade", "pip")
Invoke-Checked $VenvPython @("-m", "pip", "install", "--index-url", "https://download.pytorch.org/whl/cpu", "torch", "torchaudio", "torchvision")
Invoke-Checked $VenvPython @("-m", "pip", "install", "--editable", ".[media]", "pytest")
Invoke-Checked $VenvPython @("-m", "pytest", "tests", "-q")

Write-Host "=== [4/5] Preparing a safe Git commit ===" -ForegroundColor Cyan
if (-not (Test-Path ".git")) {
    Invoke-Checked "git" @("init", "--initial-branch=$BranchName")
} else {
    $CurrentBranch = (git branch --show-current).Trim()
    if ($LASTEXITCODE -ne 0) { throw "Unable to read current Git branch." }
    if ($CurrentBranch -ne $BranchName) {
        $Exists = git branch --list $BranchName
        if ($LASTEXITCODE -ne 0) { throw "Unable to inspect local branches." }
        if ($Exists) { Invoke-Checked "git" @("switch", $BranchName) }
        else { Invoke-Checked "git" @("switch", "-c", $BranchName) }
    }
}
Invoke-Checked "git" @("add", "-A")
$Staged = @(git diff --cached --name-only)
if ($LASTEXITCODE -ne 0) { throw "Unable to inspect staged paths." }
$Unsafe = @($Staged | Where-Object {
    $IsRawMediaPayload = $_ -match '^raw_media/' -and (Split-Path $_ -Leaf) -ne ".gitkeep"
    $IsRawMediaPayload -or
    $_ -match '(^|/)(\.env($|\.)|\.envrc$|\.npmrc$|\.pypirc$|\.netrc$|\.pgpass$|\.my\.cnf$|\.vault-token$|\.docker/|\.kube/|\.aws/|\.ssh/|\.azure/|\.gcloud/|\.terraform/|id_rsa|id_ecdsa|id_ed25519|.*\.pem$|.*\.p8$|.*\.p12$|.*\.pfx$|.*\.key$|.*\.crt$|.*\.cer$|.*\.der$|.*\.jks$|.*\.keystore$|.*\.kdbx$|.*credentials.*|.*secret.*|checkpoints/|vault/|embeddings/)' -or
    $_ -match '\.(sqlite|sqlite3|db|pt|pth|ckpt|safetensors)$'
})
if ($Unsafe.Count -gt 0) {
    Invoke-Checked "git" @("reset")
    throw "Sensitive/local artifacts were staged and have been unstaged: $($Unsafe -join ', ')"
}
if ($Staged.Count -gt 0) {
    Invoke-Checked "git" @("-c", "user.name=DreamCo Bootstrap", "-c", "user.email=dreamco-bootstrap@users.noreply.github.com", "commit", "-m", "chore(media): bootstrap standalone Media Studio package")
}

if ($SkipPush) {
    Write-Host "Setup and tests completed. --SkipPush requested; no remote changes made." -ForegroundColor Green
    exit 0
}

Write-Host "=== [5/5] Publishing to GitHub without force-push ===" -ForegroundColor Cyan
if (-not (Get-Command gh.exe -ErrorAction SilentlyContinue)) { throw "GitHub CLI (gh) is required." }
Invoke-Checked "gh" @("auth", "status")
& gh repo view $Remote *> $null
$RepoExists = ($LASTEXITCODE -eq 0)
if (-not $RepoExists) {
    if ($Public) { Invoke-Checked "gh" @("repo", "create", $Remote, "--public") }
    else { Invoke-Checked "gh" @("repo", "create", $Remote, "--private") }
}

if ($Public) { $ExpectedVisibility = "PUBLIC" } else { $ExpectedVisibility = "PRIVATE" }
$ActualVisibility = (& gh repo view $Remote --json visibility --jq ".visibility").Trim()
if ($LASTEXITCODE -ne 0) { throw "Unable to verify GitHub repository visibility." }
if ($ActualVisibility -ne $ExpectedVisibility) {
    throw "Repository visibility is $ActualVisibility, expected $ExpectedVisibility; refusing to change it automatically."
}

$ExpectedHttps = "https://github.com/$Remote.git"
$ExpectedSsh = "git@github.com:$Remote.git"
$Origin = git remote get-url origin 2>$null
if ($LASTEXITCODE -eq 0) {
    if (($Origin.Trim() -ne $ExpectedHttps) -and ($Origin.Trim() -ne $ExpectedSsh)) {
        throw "origin points to '$Origin', not $Remote; refusing to replace it."
    }
} else {
    Invoke-Checked "git" @("remote", "add", "origin", $ExpectedHttps)
}
Invoke-Checked "git" @("push", "--set-upstream", "origin", $BranchName)
Write-Host "Published: https://github.com/$Remote" -ForegroundColor Green
