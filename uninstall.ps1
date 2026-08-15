param([string]$Targets = "")
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$extra = @("--uninstall")
if ($Targets) { $extra += "--targets"; $extra += $Targets }
& (Join-Path $here "install.ps1") @extra @args
exit $LASTEXITCODE
