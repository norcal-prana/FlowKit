<#
.SYNOPSIS
    Sets up the environment for GitForce Sync script execution on Windows
.DESCRIPTION
    This script installs all prerequisites and configures the environment
    for running the GitForce Sync Python script on Windows systems.
.EXAMPLE
    .\setup_gitforce_env.ps1
    .\setup_gitforce_env.ps1 -ProjectPath "C:\MyProject\GitForceSync"

    # Skip Python installation if already installed
    .\setup_gitforce_env.ps1 -SkipPythonInstall

    # Skip multiple components
    .\setup_gitforce_env.ps1 -SkipPythonInstall -SkipGitInstall

    # After Setup
    # Activate the environment
    .\activate_env.ps1

    # Test connectivity
    .\helpers\test_connectivity.ps1

    # Place your gitforce_sync.py script in the project directory
    # Edit the .env file with your actual settings
    # Then run your sync commands

#>

param(
    [string]$ProjectPath = "C:\GitForceSync",
    [switch]$SkipPythonInstall,
    [switch]$SkipGitInstall,
    [switch]$SkipPerforceInstall
)

# Set execution policy for current user if needed
$currentPolicy = Get-ExecutionPolicy -Scope CurrentUser
if ($currentPolicy -eq "Restricted") {
    Write-Host "Setting execution policy to RemoteSigned for current user..." -ForegroundColor Yellow
    Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser -Force
}

# Function to check if a command exists
function Test-CommandExists {
    param($Command)
    try {
        Get-Command $Command -ErrorAction Stop | Out-Null
        return $true
    }
    catch {
        return $false
    }
}

# Function to check if winget is available
function Test-WingetAvailable {
    return Test-CommandExists "winget"
}

# Function to check if chocolatey is available
function Test-ChocolateyAvailable {
    return Test-CommandExists "choco"
}

Write-Host "=== GitForce Sync Environment Setup for Windows ===" -ForegroundColor Green
Write-Host "Project Path: $ProjectPath" -ForegroundColor Cyan

# Create project directory
Write-Host "`nCreating project directory..." -ForegroundColor Yellow
if (!(Test-Path $ProjectPath)) {
    New-Item -ItemType Directory -Path $ProjectPath -Force | Out-Null
    Write-Host "Created directory: $ProjectPath" -ForegroundColor Green
} else {
    Write-Host "Directory already exists: $ProjectPath" -ForegroundColor Green
}

Set-Location $ProjectPath

# Check and install Python
if (!$SkipPythonInstall) {
    Write-Host "`nChecking Python installation..." -ForegroundColor Yellow

    if (Test-CommandExists "python") {
        $pythonVersion = python --version 2>&1
        Write-Host "Python found: $pythonVersion" -ForegroundColor Green

        # Check if version is 3.8 or higher
        $versionMatch = $pythonVersion -match "Python (\d+)\.(\d+)"
        if ($versionMatch) {
            $majorVersion = [int]$matches[1]
            $minorVersion = [int]$matches[2]
            if ($majorVersion -lt 3 -or ($majorVersion -eq 3 -and $minorVersion -lt 8)) {
                Write-Host "Python version is too old. Need Python 3.8 or higher." -ForegroundColor Red
                $installPython = $true
            } else {
                $installPython = $false
            }
        } else {
            $installPython = $true
        }
    } else {
        Write-Host "Python not found. Installing..." -ForegroundColor Red
        $installPython = $true
    }

    if ($installPython) {
        if (Test-WingetAvailable) {
            Write-Host "Installing Python using winget..." -ForegroundColor Yellow
            winget install Python.Python.3.11 --silent
        } elseif (Test-ChocolateyAvailable) {
            Write-Host "Installing Python using Chocolatey..." -ForegroundColor Yellow
            choco install python -y
        } else {
            Write-Host "Please install Python 3.8+ manually from https://python.org" -ForegroundColor Red
            Write-Host "Or install winget/chocolatey package manager first" -ForegroundColor Red
            pause
        }

        # Refresh PATH
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
    }
}

# Check and install Git
if (!$SkipGitInstall) {
    Write-Host "`nChecking Git installation..." -ForegroundColor Yellow

    if (Test-CommandExists "git") {
        $gitVersion = git --version
        Write-Host "Git found: $gitVersion" -ForegroundColor Green
    } else {
        Write-Host "Git not found. Installing..." -ForegroundColor Red

        if (Test-WingetAvailable) {
            Write-Host "Installing Git using winget..." -ForegroundColor Yellow
            winget install Git.Git --silent
        } elseif (Test-ChocolateyAvailable) {
            Write-Host "Installing Git using Chocolatey..." -ForegroundColor Yellow
            choco install git -y
        } else {
            Write-Host "Please install Git manually from https://git-scm.com" -ForegroundColor Red
            pause
        }

        # Refresh PATH
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
    }
}

# Check and install Perforce
if (!$SkipPerforceInstall) {
    Write-Host "`nChecking Perforce installation..." -ForegroundColor Yellow

    if (Test-CommandExists "p4") {
        $p4Version = p4 -V | Select-Object -First 1
        Write-Host "Perforce found: $p4Version" -ForegroundColor Green
    } else {
        Write-Host "Perforce not found. Installing..." -ForegroundColor Red

        if (Test-ChocolateyAvailable) {
            Write-Host "Installing Perforce using Chocolatey..." -ForegroundColor Yellow
            choco install perforce -y
        } else {
            Write-Host "Please install Perforce Command Line Client manually from:" -ForegroundColor Red
            Write-Host "https://www.perforce.com/downloads/helix-command-line-client-p4" -ForegroundColor Red
            Write-Host "Or install Chocolatey package manager first" -ForegroundColor Red
            pause
        }

        # Refresh PATH
        $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
    }
}

# Create Python virtual environment
Write-Host "`nSetting up Python virtual environment..." -ForegroundColor Yellow

if (Test-Path "venv") {
    Write-Host "Virtual environment already exists" -ForegroundColor Green
} else {
    python -m venv venv
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Virtual environment created successfully" -ForegroundColor Green
    } else {
        Write-Host "Failed to create virtual environment" -ForegroundColor Red
        exit 1
    }
}

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& ".\venv\Scripts\Activate.ps1"

if ($LASTEXITCODE -ne 0) {
    Write-Host "Failed to activate virtual environment. Trying to fix execution policy..." -ForegroundColor Yellow
    Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser -Force
    & ".\venv\Scripts\Activate.ps1"
}

# Create requirements.txt
Write-Host "`nCreating requirements.txt..." -ForegroundColor Yellow
$requirementsContent = @"
python-gitlab>=3.0.0
p4python>=2021.1
python-dotenv>=0.19.0
"@

$requirementsContent | Out-File -FilePath "requirements.txt" -Encoding utf8
Write-Host "Created requirements.txt" -ForegroundColor Green

# Install Python dependencies
Write-Host "`nInstalling Python dependencies..." -ForegroundColor Yellow
# pip install --upgrade pip
python -m pip install --upgrade pip
pip install -r requirements.txt

if ($LASTEXITCODE -eq 0) {
    Write-Host "Python dependencies installed successfully" -ForegroundColor Green
} else {
    Write-Host "Failed to install some Python dependencies" -ForegroundColor Red
}

# Create sample .env file
Write-Host "`nCreating sample .env file..." -ForegroundColor Yellow
$envContent = @"
# Git Configuration
GITLAB_URL=https://<gitlab_url>
GITLAB_TOKEN=<gitlab_token>
GITLAB_PROJECT_ID=<gitlab_project_id>

# Perforce Configuration
P4_PORT=perforce:1666
P4_USER=<p4_user>
P4_CLIENT=<p4_client>
P4_DEPOT_PATH=<p4_depot_path>
P4_WORKSPACE=<p4_workspace>

# Optional Settings
#EXCLUDE_PATTERNS=*.log,*.tmp,*.cache
"@

if (!(Test-Path ".env")) {
    $envContent | Out-File -FilePath ".env" -Encoding utf8
    Write-Host "Created sample .env file - PLEASE EDIT WITH YOUR SETTINGS" -ForegroundColor Green
} else {
    Write-Host ".env file already exists - not overwriting" -ForegroundColor Yellow
}

# Create activation script
Write-Host "`nCreating environment activation script..." -ForegroundColor Yellow
$activateScript = @"
# GitForce Sync Environment Activation Script
Write-Host "Activating GitForce Sync environment..." -ForegroundColor Green

# Change to project directory
Set-Location "$ProjectPath"

# Activate virtual environment
if (Test-Path "venv\Scripts\Activate.ps1") {
    & ".\venv\Scripts\Activate.ps1"
    Write-Host "Virtual environment activated" -ForegroundColor Green
} else {
    Write-Host "Virtual environment not found!" -ForegroundColor Red
}

# Check P4 login status
Write-Host "Checking Perforce login status..." -ForegroundColor Yellow
try {
    `$p4Status = p4 login -s 2>`$null
    if (`$LASTEXITCODE -eq 0) {
        Write-Host "Perforce login is valid" -ForegroundColor Green
    } else {
        Write-Host "Perforce login required. Run: p4 login" -ForegroundColor Yellow
    }
} catch {
    Write-Host "Perforce not available or not configured" -ForegroundColor Red
}

Write-Host "`nEnvironment ready! You can now run:" -ForegroundColor Cyan
Write-Host "python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --git-project-id 12345 --dry-run" -ForegroundColor White
"@

$activateScript | Out-File -FilePath "activate_env.ps1" -Encoding utf8
Write-Host "Created activate_env.ps1 script" -ForegroundColor Green

# Create helper scripts directory
Write-Host "`nCreating helper scripts..." -ForegroundColor Yellow
$helpersDir = "helpers"
if (!(Test-Path $helpersDir)) {
    New-Item -ItemType Directory -Path $helpersDir | Out-Null
}

# Create test connectivity script
$testScript = @"
# Test GitForce Sync Connectivity
Write-Host "=== Testing GitForce Sync Connectivity ===" -ForegroundColor Green

# Load environment
if (Test-Path ".env") {
    Get-Content ".env" | ForEach-Object {
        if (`$_ -match "^([^#][^=]+)=(.*)$") {
            [Environment]::SetEnvironmentVariable(`$matches[1], `$matches[2], "Process")
        }
    }
    Write-Host "Environment variables loaded" -ForegroundColor Green
} else {
    Write-Host ".env file not found!" -ForegroundColor Red
    exit 1
}

# Test GitLab connectivity
Write-Host "`nTesting GitLab connectivity..." -ForegroundColor Yellow
try {
    `$gitlabUrl = [Environment]::GetEnvironmentVariable("GITLAB_URL", "Process")
    `$gitlabToken = [Environment]::GetEnvironmentVariable("GITLAB_TOKEN", "Process")
    `$projectMappings = [Environment]::GetEnvironmentVariable("PROJECT_MAPPINGS", "Process")
    `$gitlabProjectId = if (`$projectMappings -match '^(\d+):') { `$matches[1] }

    if (`$gitlabUrl -and `$gitlabToken -and `$gitlabProjectId) {
        # Test GitLab API connectivity
        `$headers = @{
            "PRIVATE-TOKEN" = `$gitlabToken
            "Content-Type" = "application/json"
        }

        `$apiUrl = "`$(`$gitlabUrl.TrimEnd('/'))/api/v4/projects/`$gitlabProjectId"

        Write-Host "Testing GitLab API connection to: `$apiUrl" -ForegroundColor Cyan

        try {
            `$response = Invoke-RestMethod -Uri `$apiUrl -Headers `$headers -Method Get -TimeoutSec 30

            if (`$response) {
                Write-Host "GitLab API accessible" -ForegroundColor Green
                Write-Host "Project: `$(`$response.name)" -ForegroundColor Green
                Write-Host "Project ID: `$(`$response.id)" -ForegroundColor Green
                Write-Host "Default Branch: `$(`$response.default_branch)" -ForegroundColor Green

                # Test repository clone URL access
                `$cloneUrl = `$response.http_url_to_repo
                if (`$cloneUrl) {
                    Write-Host "Testing repository clone access..." -ForegroundColor Cyan

                    # Create a temporary directory for testing
                    `$tempDir = Join-Path $env:TEMP "gitlab_test_`$(Get-Random)"

                    try {
                        # Test git ls-remote with GitLab token authentication
                        `$cloneUrlWithToken = `$cloneUrl -replace "https://", "https://oauth2:`$(`$gitlabToken)@"

                        `$gitResult = git ls-remote `$cloneUrlWithToken HEAD 2>&1
                        if (`$LASTEXITCODE -eq 0) {
                            Write-Host "Git repository clone access verified" -ForegroundColor Green
                        } else {
                            Write-Host "Git repository clone access failed: `$gitResult" -ForegroundColor Red
                        }
                    } catch {
                        Write-Host "Git repository test failed: `$_" -ForegroundColor Red
                    }
                }
            } else {
                Write-Host "GitLab API returned empty response" -ForegroundColor Red
            }
        } catch {
            `$errorMessage = `$_.Exception.Message
            if (`$_.Exception.Response) {
                `$statusCode = `$_.Exception.Response.StatusCode.value__
                Write-Host "GitLab API request failed with status code: `$statusCode" -ForegroundColor Red

                switch (`$statusCode) {
                    401 { Write-Host "Authentication failed - check GITLAB_TOKEN" -ForegroundColor Red }
                    403 { Write-Host "Access forbidden - check token permissions" -ForegroundColor Red }
                    404 { Write-Host "Project mappings not found - check PROJECT_MAPPINGS" -ForegroundColor Red }
                    default { Write-Host "HTTP Error: `$errorMessage" -ForegroundColor Red }
                }
            } else {
                Write-Host "GitLab API connection failed: `$errorMessage" -ForegroundColor Red
            }
        }
    } else {
        `$missingVars = @()
        if (-not `$gitlabUrl) { `$missingVars += "GITLAB_URL" }
        if (-not `$gitlabToken) { `$missingVars += "GITLAB_TOKEN" }
        if (-not `$gitlabProjectId) { `$missingVars += "PROJECT_MAPPINGS" }

        Write-Host "Missing GitLab environment variables: `$(`$missingVars -join ', ')" -ForegroundColor Red
    }
} catch {
    Write-Host "GitLab connectivity test failed: `$_" -ForegroundColor Red
}

# Test Perforce connectivity
Write-Host "`nTesting Perforce connectivity..." -ForegroundColor Yellow
try {
    p4 info
    if (`$LASTEXITCODE -eq 0) {
        Write-Host "Perforce server accessible" -ForegroundColor Green
    } else {
        Write-Host "Perforce server not accessible" -ForegroundColor Red
    }
} catch {
    Write-Host "Perforce test failed: `$_" -ForegroundColor Red
}

Write-Host "`nConnectivity test completed" -ForegroundColor Green
"@

$testScript | Out-File -FilePath "$helpersDir\test_connectivity.ps1" -Encoding utf8

# Summary
Write-Host "`n=== Setup Complete ===" -ForegroundColor Green
Write-Host "Project directory: $ProjectPath" -ForegroundColor Cyan
Write-Host "`nNext steps:" -ForegroundColor Yellow
Write-Host "1. Edit the .env file with your actual configuration" -ForegroundColor White
Write-Host "2. Copy your gitforce_sync.py script to this directory" -ForegroundColor White
Write-Host "3. Run: .\activate_env.ps1 to activate the environment" -ForegroundColor White
Write-Host "4. Run: p4 login (if not already logged in)" -ForegroundColor White
Write-Host "5. Test connectivity: .\helpers\test_connectivity.ps1" -ForegroundColor White
Write-Host "6. Run your sync script with desired options" -ForegroundColor White

Write-Host "`nExample usage:" -ForegroundColor Cyan
Write-Host "### Dry Run (recommended first)" -ForegroundColor White
Write-Host "python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --dry-run" -ForegroundColor White
Write-Host "`n"
Write-Host "### Stage Only (default behavior)" -ForegroundColor White
Write-Host "python gitforce_sync.py --sync-direction gitlab-to-p4 --commit-id abc123def456" -ForegroundColor White
Write-Host "`n"
Write-Host "### Full Sync with Commit" -ForegroundColor White
Write-Host "python gitforce_sync.py --sync-direction p4-to-gitlab --changelist 12345 --commit" -ForegroundColor White

Write-Host "`nSetup completed successfully!" -ForegroundColor Green
