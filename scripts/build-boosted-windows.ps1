$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

# Build from the checkout so the desktop's dynamic plugin loader can discover
# the same module tree as a source installation.
$pyIcuWheel = 'PyICU-2.16.2-cp312-cp312-win_amd64.whl'
python -m pip install "https://github.com/cgohlke/pyicu-build/releases/download/v2.16.2/$pyIcuWheel"

$release = $env:GITHUB_REF_NAME
if ($release -notmatch '^v(\d+\.\d+\.\d+)(?:-boosted\.\d+)$') {
    throw 'Expected a tag like v4.0.0-boosted.1'
}
$version = $Matches[1]
$env:SETUPTOOLS_SCM_PRETEND_VERSION = "$version+boosted." + $release.Split('.')[-1]
python -m pip install -e . 'pyinstaller==6.22.3' 'pymupdf==1.27.2.2'
Set-Content -Path openlp/.version -Value $version -Encoding ascii
New-Item -ItemType Directory -Force openlp/i18n | Out-Null
Get-ChildItem resources/i18n/*.ts | ForEach-Object {
    pyside6-lrelease -silent $_.FullName -qm "openlp/i18n/$($_.BaseName).qm"
}

python -m PyInstaller --noconfirm --windowed --name 'OpenLP Boosted' --collect-all openlp --collect-all qtawesome --exclude-module PyQt5 --exclude-module PyQt6 run_openlp.py

Copy-Item -Recurse openlp/plugins, openlp/i18n -Destination 'dist/OpenLP Boosted'
foreach ($resource in @('core/display/html', 'core/lib/json', 'core/ui/fonts')) {
    $target = Join-Path 'dist/OpenLP Boosted' (Split-Path $resource -Parent)
    New-Item -ItemType Directory -Force $target | Out-Null
    Copy-Item -Recurse "openlp/$resource" -Destination $target
}
Copy-Item openlp/.version, LICENSE, copyright.txt -Destination 'dist/OpenLP Boosted'

$installer = "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe"
if (!(Test-Path $installer)) {
    choco install innosetup --yes --no-progress
}
& $installer "/DAppVersion=$version" "/DReleaseTag=$release" scripts/boosted-installer.iss
