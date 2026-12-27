$ErrorActionPreference='Stop'
$Project=Split-Path $PSScriptRoot -Parent
$TestDirectory=Join-Path $env:LOCALAPPDATA 'goldi-dev\onboarding-test'
New-Item -ItemType Directory -Force $TestDirectory | Out-Null
foreach($Name in @('OnboardingHandlers.h','OnboardingPolicy.h')) {Copy-Item (Join-Path $Project "firmware\central\$Name") -Destination $TestDirectory -Force}
Copy-Item (Join-Path $Project 'tests\firmware\test_onboarding.cpp') -Destination $TestDirectory -Force
$FirstBoot=Get-Content (Join-Path $Project 'firmware\central\FirstBoot.cpp') -Raw
$Start=$FirstBoot.IndexOf('bool mountInternalStorage()')
$End=$FirstBoot.IndexOf('bool prepareLocalIdentity()')
$FirstBoot.Substring($Start,$End-$Start) | Set-Content (Join-Path $TestDirectory 'MountProduction.h') -Encoding utf8
docker run --rm --network none --mount "type=bind,source=$TestDirectory,target=/test,readonly" pico-notruf-sil:0.9.0 sh -c 'g++ -std=c++17 -Wall -Wextra -Werror -Wno-parentheses -Wno-unused-variable -Wno-misleading-indentation -fsanitize=address,undefined -g /test/test_onboarding.cpp -I/test -o /tmp/setup-check && /tmp/setup-check'
if($LASTEXITCODE){throw 'Onboarding handler checks failed'}

