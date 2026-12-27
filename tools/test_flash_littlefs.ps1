$ErrorActionPreference='Stop'
$Project=Split-Path $PSScriptRoot -Parent
$Local=Join-Path $env:LOCALAPPDATA 'goldi-dev'
& (Join-Path $Local 'venv\Scripts\python.exe') (Join-Path $Project 'tools\prepare_littlefs_tests.py')
if($LASTEXITCODE){throw 'Pinned LittleFS preparation failed'}
$TestDirectory=Join-Path $Local 'littlefs-tests'
foreach($Name in @('SegmentJournal.h','FlashJournal.h','InternalBudget.h')) {Copy-Item (Join-Path $Project "firmware\central\$Name") -Destination $TestDirectory -Force}
Copy-Item (Join-Path $Project 'tests\firmware\test_flash_littlefs.cpp') -Destination $TestDirectory -Force
docker run --rm --network none --mount "type=bind,source=$TestDirectory,target=/test,readonly" pico-notruf-sil:0.9.0 sh -c 'gcc -std=c99 -fexceptions -DLFS_NO_DEBUG -DLFS_NO_WARN -DLFS_NO_ERROR -fsanitize=address,undefined -g -c /test/lfs.c -I/test -o /tmp/lfs.o && gcc -std=c99 -fexceptions -fsanitize=address,undefined -g -c /test/lfs_util.c -I/test -o /tmp/lfs_util.o && g++ -std=c++17 -Wall -Wextra -Werror -Wno-misleading-indentation -fsanitize=address,undefined -g /test/test_flash_littlefs.cpp /tmp/lfs.o /tmp/lfs_util.o -I/test -o /tmp/space-check && /tmp/space-check'
if($LASTEXITCODE){throw 'LittleFS power-cut/space checks failed'}
