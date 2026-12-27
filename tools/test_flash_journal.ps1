$ErrorActionPreference='Stop'
$Project=Split-Path $PSScriptRoot -Parent
$TestDirectory=Join-Path $env:LOCALAPPDATA 'goldi-dev\flash-journal-test'
New-Item -ItemType Directory -Force $TestDirectory | Out-Null
foreach($Name in @('SegmentJournal.h','FlashJournal.h','InternalBudget.h')) {Copy-Item (Join-Path $Project "firmware\central\$Name") -Destination $TestDirectory -Force}
Copy-Item (Join-Path $Project 'tests\firmware\test_flash_journal.cpp') -Destination $TestDirectory -Force
docker run --rm --network none --mount "type=bind,source=$TestDirectory,target=/test,readonly" pico-notruf-sil:0.9.0 sh -c 'g++ -std=c++17 -Wall -Wextra -Werror -Wno-misleading-indentation -fsanitize=address,undefined -g /test/test_flash_journal.cpp -I/test -o /tmp/flash-check && /tmp/flash-check'
if($LASTEXITCODE){throw 'Flash journal checks failed'}
