#!/bin/zsh
set -eu
cd "${0:A:h}"
export ISLE_DEMO=1
echo "嶼釀啟動後，請在瀏覽器開啟 http://127.0.0.1:${ISLE_PORT:-5186}/"
if [[ ! -f wwwroot/app/index.html || ! -f wwwroot/app/bootstrap/bootstrap.min.css ]]; then
  echo "請先依 README.md 完成前端與後端建置，再開啟本檔。"
  exit 1
fi
echo "請保留此視窗，按 Control+C 可停止服務。"
if [[ -x bin/local-runtime/dotnet && -f bin/Release/net10.0/IsleJournal.dll ]]; then
  exec bin/local-runtime/dotnet bin/Release/net10.0/IsleJournal.dll
fi
exec dotnet run -c Release
