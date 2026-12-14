$ErrorActionPreference = 'Stop'

$ProjectRoot = $PSScriptRoot
$RequirementsFile = Join-Path $ProjectRoot 'requirements.txt'
$VenvDirectory = Join-Path $ProjectRoot '.venv'
$VenvPython = Join-Path $VenvDirectory 'Scripts\python.exe'

if (-not (Test-Path -LiteralPath $RequirementsFile)) {
    throw "requirements.txt was not found in $ProjectRoot"
}

# The included native extensions are for 64-bit CPython 3.14 on Windows.
$PythonLauncher = Get-Command 'py.exe' -ErrorAction SilentlyContinue
$BasePython = $null
$BasePythonArgs = @()

if ($PythonLauncher) {
    & $PythonLauncher.Source -3.14-64 -c "import struct, sys; print(sys.version.split()[0]); print(struct.calcsize('P') * 8)"
    if ($LASTEXITCODE -eq 0) {
        $BasePython = $PythonLauncher.Source
        $BasePythonArgs = @('-3.14-64')
    }
}

if (-not $BasePython) {
    $PythonCommand = Get-Command 'python.exe' -ErrorAction SilentlyContinue
    if (-not $PythonCommand) {
        throw 'Python 3.14 64-bit was not found. Install it, then run setup.ps1 again.'
    }

    & $PythonCommand.Source -c "import struct, sys; print(sys.version.split()[0]); print(struct.calcsize('P') * 8)"
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not start Python. Install Python 3.14 64-bit, then try again.'
    }
    $PythonInfo = & $PythonCommand.Source -c "import struct, sys; print(f'{sys.version_info.major}.{sys.version_info.minor}'); print(struct.calcsize('P') * 8)"
    if ($LASTEXITCODE -ne 0 -or $PythonInfo[0] -ne '3.14' -or $PythonInfo[1] -ne '64') {
        throw 'This project currently needs Python 3.14, 64-bit. Install that version, then run setup.ps1 again.'
    }
    $BasePython = $PythonCommand.Source
}

if (-not (Test-Path -LiteralPath $VenvPython)) {
    Write-Host 'Creating the project Python environment...'
    & $BasePython @BasePythonArgs -m venv $VenvDirectory
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not create the project environment.'
    }
}

Write-Host 'Installing the Python libraries listed in requirements.txt...'
& $VenvPython -m pip install -r $RequirementsFile
if ($LASTEXITCODE -ne 0) {
    throw 'Installing Python libraries failed. Check your internet connection and try again.'
}

$NodeCommand = Get-Command 'node.exe' -ErrorAction SilentlyContinue
$NpmCommand = Get-Command 'npm.cmd' -ErrorAction SilentlyContinue
$PyrightCommand = Get-Command 'pyright-langserver.cmd' -ErrorAction SilentlyContinue
if (-not $NodeCommand -or -not $NpmCommand) {
    Write-Warning 'Node.js was not found. The app can run, but Pyright code diagnostics need Node.js and Pyright.'
    Write-Host 'After installing Node.js, install Pyright with: npm install -g pyright@1.1.413'
} elseif (-not $PyrightCommand) {
    Write-Warning 'Pyright was not found. Install it with: npm install -g pyright@1.1.413'
}

Write-Host ''
Write-Host 'Python setup is complete.'
Write-Host 'The next portability step is updating the Qt/OpenCV paths in supernovaEngine.py.'
Write-Host 'The app is not started by this setup script.'

