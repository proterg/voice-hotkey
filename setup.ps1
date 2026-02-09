# setup.ps1 — Install dependencies and optionally configure Claude Code auto-launch hook
# Run: powershell -ExecutionPolicy Bypass -File setup.ps1

Write-Host ""
Write-Host "=== Voice Hotkey Setup ===" -ForegroundColor Cyan
Write-Host ""

# 1. Install Python dependencies
Write-Host "[1/2] Installing Python dependencies..." -ForegroundColor Yellow
pip install -r "$PSScriptRoot\requirements.txt"
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: pip install failed. Make sure Python and pip are on your PATH." -ForegroundColor Red
    exit 1
}
Write-Host "Dependencies installed." -ForegroundColor Green

# 2. Optional: Claude Code auto-launch hook
Write-Host ""
Write-Host "[2/2] Claude Code integration (optional)" -ForegroundColor Yellow
Write-Host "This adds a SessionStart hook so voice-input.py launches automatically"
Write-Host "whenever you open Claude Code. You can skip this and run the script manually."
Write-Host ""

$answer = Read-Host "Add Claude Code auto-launch hook? (y/N)"
if ($answer -eq "y" -or $answer -eq "Y") {
    $hooksPath = "$env:USERPROFILE\.claude\hooks.json"
    $scriptPath = ($PSScriptRoot + "\voice-input.py") -replace '\\', '/'

    $hookCommand = "powershell -ExecutionPolicy Bypass -NoProfile -Command `"if (-not (Get-Process python -ErrorAction SilentlyContinue | Where-Object { `$_.CommandLine -like '*voice-input*' })) { Start-Process -WindowStyle Hidden python -ArgumentList '$scriptPath' }`""

    $newHook = @{
        hooks = @(
            @{
                type    = "command"
                command = $hookCommand
                timeout = 5
            }
        )
    }

    if (Test-Path $hooksPath) {
        $config = Get-Content $hooksPath -Raw | ConvertFrom-Json

        # Ensure hooks object exists
        if (-not $config.hooks) {
            $config | Add-Member -NotePropertyName "hooks" -NotePropertyValue @{}
        }

        # Check if SessionStart already has a voice-input hook
        $existing = $false
        if ($config.hooks.SessionStart) {
            foreach ($entry in $config.hooks.SessionStart) {
                foreach ($h in $entry.hooks) {
                    if ($h.command -like "*voice-input*") {
                        $existing = $true
                    }
                }
            }
        }

        if ($existing) {
            Write-Host "Hook already configured, skipping." -ForegroundColor Green
        } else {
            if (-not $config.hooks.SessionStart) {
                $config.hooks | Add-Member -NotePropertyName "SessionStart" -NotePropertyValue @()
            }
            $config.hooks.SessionStart += $newHook
            $config | ConvertTo-Json -Depth 10 | Set-Content $hooksPath -Encoding UTF8
            Write-Host "Hook added to $hooksPath" -ForegroundColor Green
        }
    } else {
        # Create new hooks.json
        $null = New-Item -Path (Split-Path $hooksPath) -ItemType Directory -Force
        $config = @{
            hooks = @{
                SessionStart = @($newHook)
            }
        }
        $config | ConvertTo-Json -Depth 10 | Set-Content $hooksPath -Encoding UTF8
        Write-Host "Created $hooksPath with voice hook." -ForegroundColor Green
    }
} else {
    Write-Host "Skipped. Run manually with: python voice-input.py" -ForegroundColor Gray
}

Write-Host ""
Write-Host "=== Setup complete ===" -ForegroundColor Cyan
Write-Host "Run:  python voice-input.py"
Write-Host "Hotkey: Ctrl+F1 to start/stop recording"
Write-Host ""
