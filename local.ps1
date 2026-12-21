param([ValidateSet('init','api','worker','token','web','eval','check','compose')][string]$Action='init')
$ErrorActionPreference='Stop'
$python=Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
if (!(Test-Path -LiteralPath $python)) {
    if ($Action -eq 'compose') { $python='python' }
    else { throw 'Create .venv with Python 3.12 and install requirements.txt. See docs/setup.md.' }
}
& $python (Join-Path $PSScriptRoot 'manage.py') $Action
exit $LASTEXITCODE
