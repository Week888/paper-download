# Windows installer. Forwards all args to install.py
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
#   powershell -ExecutionPolicy Bypass -File .\install.ps1 -Link
param(
    [switch]$Link,
    [switch]$Project,
    [switch]$Playwright,
    [switch]$Uninstall,
    [string]$Targets = ""
)
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { $py = Get-Command python3 -ErrorAction SilentlyContinue }
if (-not $py) { throw "python not found on PATH" }

$argv = @()
if ($Link) { $argv += "--link" }
if ($Project) { $argv += "--project" }
if ($Playwright) { $argv += "--playwright" }
if ($Uninstall) { $argv += "--uninstall" }
if ($Targets) { $argv += "--targets"; $argv += $Targets }
# also pass leftover --flags from raw invocation
$argv += $args

& $py.Source (Join-Path $here "install.py") @argv
exit $LASTEXITCODE
