$ErrorActionPreference='Stop'
$Project=Split-Path $PSScriptRoot -Parent
$TestDirectory=Join-Path $env:LOCALAPPDATA 'goldi-dev\sd-journal-test'
New-Item -ItemType Directory -Force $TestDirectory | Out-Null
foreach($Name in @('SegmentJournal.h','SdJournal.h','BoundedQueue.h','SdStore.h','SdStore.cpp','FlashJournal.h','InternalBudget.h','StorageHandoff.h')) {Copy-Item (Join-Path $Project "firmware\central\$Name") -Destination $TestDirectory -Force}
Copy-Item (Join-Path $Project 'tests\firmware\test_sd_journal.cpp') -Destination $TestDirectory -Force
docker run --rm --network none --tmpfs /quota:rw,size=2m --mount "type=bind,source=$TestDirectory,target=/test,readonly" pico-notruf-sil:0.9.0 sh -c 'g++ -std=c++17 -Wall -Wextra -Werror -Wno-misleading-indentation -fsanitize=address,undefined -g /test/test_sd_journal.cpp /test/SdStore.cpp -I/test -o /tmp/sd-check && /tmp/sd-check'
if($LASTEXITCODE){throw 'SD journal checks failed'}
