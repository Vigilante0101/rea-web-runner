$ErrorActionPreference = "Stop"
Get-Process -Name "REA-Runner" -ErrorAction SilentlyContinue | Stop-Process -Force
Set-Location -Path $PSScriptRoot
pyinstaller --noconfirm --onefile --windowed --name REA-Runner .\src\rea_gui.py
Write-Host "Built successfully: $PSScriptRoot\dist\REA-Runner.exe" -ForegroundColor Green
