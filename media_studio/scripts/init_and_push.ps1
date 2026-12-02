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

Write-Host "=== [1/5] Checking repository inputs ===" -ForegroundColor Cyan
$Required = @(
    "pyproject.toml", ".gitignore", "README.md",
    "core/consent_vault.py", "core/checkpoint_loader.py",
    "core/model_runtime.py", "core/media_assembler.py",
    "engines/identity_encoder.py", "engines/image_diffusion.py",
    "engines/video_generator.py", "engines/lip_sync.py",
    "engines/music_composer.py", "training/prepare_datasets.py",
    "training/train_stage1.py", "training/train_visual_music.py",
    "tests", ".dreamco/capability.json",
    ".github/workflows/ci.yml"
)
$Missing = @($Required | Where-Object { -not (Test-Path $_) })
if ($Missing.Count -gt 0) {
    throw "Missing required package files; refusing to scaffold fake source files: $($Missing -join ', ')"
}

if (Test-Path ".git") {
    $InitialStatus = @(git status --porcelain)
    if ($LASTEXITCODE -ne 0) { throw "Unable to inspect Git working tree." }
    if ($InitialStatus.Count -gt 0) {
        throw "Working tree is not clean. Commit or stash existing work before running this publisher; no files were staged."
    }
}

Write-Host "=== [2/5] Creating non-destructive package and local media folders ===" -ForegroundColor Cyan
$Dirs = @(
    "core", "engines", "training", "tests", "scripts",
    "raw_media/voice", "raw_media/music", "raw_media/videos"
)
foreach ($Dir in $Dirs) { New-Item -ItemType Directory -Force -Path $Dir | Out-Null }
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

Write-Host "=== [3/5] Installing dependencies and running the complete test suite ===" -ForegroundColor Cyan
$Python = (Get-Command python -ErrorAction SilentlyContinue)
if (-not $Python) { $Python = (Get-Command py -ErrorAction SilentlyContinue) }
if (-not $Python) { throw "Python 3.10+ is required." }
$PythonExe = $Python.Source
$PythonPrefix = @()
if ((Split-Path -Leaf $PythonExe) -match "^py(\.exe)?$") { $PythonPrefix = @("-3") }
Invoke-Checked $PythonExe ($PythonPrefix + @("-c", "import sys; assert sys.version_info >= (3,10), 'Python 3.10+ required'"))

if (-not (Test-Path ".venv")) {
    Invoke-Checked $PythonExe ($PythonPrefix + @("-m", "venv", ".venv"))
}
$VenvPython = Join-Path $Root ".venv/Scripts/python.exe"
if (-not (Test-Path $VenvPython)) { throw "Virtual environment Python was not created at $VenvPython" }

Invoke-Checked $VenvPython @("-m", "pip", "install", "--upgrade", "pip")
Invoke-Checked $VenvPython @("-m", "pip", "install", "--index-url", "https://download.pytorch.org/whl/cpu", "torch", "torchaudio", "torchvision")
Invoke-Checked $VenvPython @("-m", "pip", "install", "av", "soundfile", "pytest")
Invoke-Checked $VenvPython @("-m", "pip", "install", "--editable", ".", "--no-deps")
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
    $IsMediaPayload = $_ -match '^raw_media/' -and (Split-Path $_ -Leaf) -ne ".gitkeep"
    $IsMediaPayload -or
    $_ -match '(^|/)(\.env($|\.)|id_rsa|id_ed25519|.*\.pem$|.*\.p12$|.*\.key$|checkpoints/|vault/|embeddings/)' -or
    $_ -match '\.(sqlite|sqlite3|db|pt|pth|ckpt|safetensors)
if ($Unsafe.Count -gt 0) {
    Invoke-Checked "git" @("reset")
    throw "Sensitive/local artifacts were staged and have been unstaged. Review .gitignore: $($Unsafe -join ', ')"
}
if ($Staged.Count -gt 0) {
    Invoke-Checked "git" @("-c", "user.name=DreamCo Bootstrap", "-c", "user.email=dreamco-bootstrap@users.noreply.github.com", "commit", "-m", "chore(media): bootstrap standalone Media Studio package")
}

if ($SkipPush) {
    Write-Host "Setup and tests completed. --SkipPush requested; no remote changes made." -ForegroundColor Green
    exit 0
}

Write-Host "=== [5/5] Publishing to GitHub without force-push ===" -ForegroundColor Cyan
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw "GitHub CLI (gh) is required." }
Invoke-Checked "gh" @("auth", "status")
& gh repo view $Remote *> $null
$RepoExists = ($LASTEXITCODE -eq 0)
if (-not $RepoExists) {
    if ($Public) { Invoke-Checked "gh" @("repo", "create", $Remote, "--public") }
    else { Invoke-Checked "gh" @("repo", "create", $Remote, "--private") }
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

})
if ($Unsafe.Count -gt 0) {
    Invoke-Checked "git" @("reset")
    throw "Sensitive/local artifacts were staged and have been unstaged. Review .gitignore: $($Unsafe -join ', ')"
}
if ($Staged.Count -gt 0) {
    Invoke-Checked "git" @("-c", "user.name=DreamCo Bootstrap", "-c", "user.email=dreamco-bootstrap@users.noreply.github.com", "commit", "-m", "chore(media): bootstrap standalone Media Studio package")
}

if ($SkipPush) {
    Write-Host "Setup and tests completed. --SkipPush requested; no remote changes made." -ForegroundColor Green
    exit 0
}

Write-Host "=== [5/5] Publishing to GitHub without force-push ===" -ForegroundColor Cyan
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw "GitHub CLI (gh) is required." }
Invoke-Checked "gh" @("auth", "status")
& gh repo view $Remote *> $null
$RepoExists = ($LASTEXITCODE -eq 0)
if (-not $RepoExists) {
    if ($Public) { Invoke-Checked "gh" @("repo", "create", $Remote, "--public") }
    else { Invoke-Checked "gh" @("repo", "create", $Remote, "--private") }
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
