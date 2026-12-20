param([ValidateSet('init','api','worker','token','web','eval')][string]$Action='init')
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if ($Action -eq 'web') {
    Set-Location web
    npm.cmd run dev -- --hostname 127.0.0.1
    exit $LASTEXITCODE
}
if (!(Test-Path -LiteralPath '.env')) {
    & $python configure.py
    if ($LASTEXITCODE) {exit $LASTEXITCODE}
}
foreach ($line in (Get-Content .env)) {
    if ($line -match '^([A-Z_][A-Z0-9_]*)=(.*)$') {
        [Environment]::SetEnvironmentVariable($Matches[1],$Matches[2],'Process')
    }
}
$workspace=$env:WORKSPACES.Split(',')[0]
switch ($Action) {
    'init' { & $python -m graphmind.db }
    'api' { & $python -m uvicorn graphmind.api:app --host 127.0.0.1 }
    'worker' { & $python -m graphmind.worker }
    'token' { Write-Output $workspace; & $python -m graphmind.token $workspace local admin }
    'eval' {
        $env:EVAL_WORKSPACE=$workspace
        $env:EVAL_TOKEN= & $python -m graphmind.token $workspace evaluator reader
        & $python -m graphmind.evaluate examples/benchmark.jsonl
    }
}
exit $LASTEXITCODE
