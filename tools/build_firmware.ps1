param([ValidateSet('central','module','mini')][string]$Target='central')
$ErrorActionPreference='Stop'
$Project=Split-Path $PSScriptRoot -Parent
$FrontendProject=$Project
# Vite/Node package resolution needs a drive path on Windows, not a UNC file URL.
if($Project.StartsWith('\\')) {
 foreach($Drive in Get-PSDrive -PSProvider FileSystem) {
  if($Drive.DisplayRoot -and $Project.StartsWith($Drive.DisplayRoot+'\',[StringComparison]::OrdinalIgnoreCase)) {
   $FrontendProject=Join-Path $Drive.Root $Project.Substring($Drive.DisplayRoot.Length+1)
   break
  }
 }
}
$Local=Join-Path $env:LOCALAPPDATA 'goldi-dev'
$BuildLocal=Join-Path $Local 'goldi-v1'
$Cli='C:\Program Files\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe'
$Python=Join-Path $Local 'venv\Scripts\python.exe'
Push-Location $Project
try {
 if($Target -eq 'mini') {
  & $Python tools/build_mini_firmware.py
  if($LASTEXITCODE){throw 'Mini firmware compilation failed'}
  return
 }
 if($Target -eq 'central') {
  Push-Location (Join-Path $FrontendProject 'frontend')
  try { & node.exe node_modules/vite/bin/vite.js build --mode device; if($LASTEXITCODE){throw 'Device web build failed'} } finally {Pop-Location}
  & $Python tools/build_assets.py; if($LASTEXITCODE){throw 'Asset build failed'}
 }
 foreach($Name in @($Target)) {
  New-Item -ItemType Directory -Force (Join-Path $BuildLocal "firmware\$Name") | Out-Null
  Copy-Item "firmware/$Name/*" (Join-Path $BuildLocal "firmware\$Name") -Force
 }
 if($Target -eq 'module') {
  foreach($File in @('partitions.csv','ModuleProtocol.h','ota_public_key.h')) {Copy-Item "firmware/central/$File" (Join-Path $BuildLocal "firmware\module\$File") -Force}
 }
 # Arduino's Windows recipe hooks invoke cmd.exe, which needs a local working directory.
 Push-Location (Join-Path $BuildLocal "firmware\$Target")
 try {
  & $Cli compile --jobs 4 --fqbn 'esp32:esp32:esp32s3:FlashSize=16M,PartitionScheme=custom,PSRAM=opi,USBMode=hwcdc,CDCOnBoot=cdc' --build-property 'upload.maximum_size=4194304' --build-path (Join-Path $BuildLocal "build-$Target") (Join-Path $BuildLocal "firmware\$Target")
  if($LASTEXITCODE){throw 'Firmware compilation failed'}
 } finally {Pop-Location}
} finally {Pop-Location}
