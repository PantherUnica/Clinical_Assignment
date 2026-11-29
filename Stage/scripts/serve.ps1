# Run only the API (the database must already be up). Listens on 127.0.0.1 only.
. "$PSScriptRoot\env.ps1"
Set-Location $StageDir
& $Python -m vetai.api.main
