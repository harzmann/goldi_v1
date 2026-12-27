$ErrorActionPreference='Stop'
$Project=Split-Path $PSScriptRoot -Parent
$TestDirectory=Join-Path $env:LOCALAPPDATA 'goldi-dev\journal-test'
New-Item -ItemType Directory -Force $TestDirectory | Out-Null
Copy-Item (Join-Path $Project 'firmware\central\SegmentJournal.h'),(Join-Path $Project 'tests\firmware\test_journal.cpp') -Destination $TestDirectory -Force
docker run --rm --network none --mount "type=bind,source=$TestDirectory,target=/test,readonly" pico-notruf-sil:0.9.0 sh -c 'g++ -std=c++17 -Wall -Wextra -Werror -fsanitize=address,undefined -g /test/test_journal.cpp -I/test -o /tmp/journal-check && /tmp/journal-check'
if($LASTEXITCODE){throw 'Journal checks failed'}
