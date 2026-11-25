#!/usr/bin/env bash
# Fails if any code outside the network gates can open a connection (docs/DESIGN.md §7.5).
# Qt: only Shared/qt/src/networkgate.* may use network classes.
# Web: only Web/src/net/ may use fetch/XMLHttpRequest/WebSocket/EventSource/sendBeacon
#      (also enforced by ESLint; this catches anything ESLint is told to ignore).
set -euo pipefail
cd "$(dirname "$0")/.."

status=0

qt_hits=$(grep -rnE 'QNetworkAccessManager|QTcpSocket|QUdpSocket|QSslSocket|QWebSocket|QLocalSocket|QHttpServer|QTcpServer|QNetworkRequest' \
    --include='*.cpp' --include='*.h' --include='*.qml' --include='*.js' \
    Shared/qt Desktop Mobile 2>/dev/null \
    | grep -vE '^Shared/qt/src/networkgate\.(h|cpp):' \
    | grep -vE '^Shared/qt/tests/' \
    | grep -vE '/build/' || true)
if [[ -n "$qt_hits" ]]; then
    echo "Network access outside Shared/qt/src/networkgate.*:"
    echo "$qt_hits"
    status=1
fi

qml_hits=$(grep -rnE 'XMLHttpRequest|WebSocket' --include='*.qml' --include='*.js' Shared/qt Desktop Mobile 2>/dev/null | grep -v '/build/' || true)
if [[ -n "$qml_hits" ]]; then
    echo "Network access from QML (use NetworkGate):"
    echo "$qml_hits"
    status=1
fi

if [[ -d Web/src ]]; then
    web_hits=$(grep -rnE '\b(fetch|XMLHttpRequest|WebSocket|EventSource|sendBeacon)\b' \
        --include='*.ts' --include='*.tsx' Web/src 2>/dev/null \
        | grep -vE '^Web/src/net/' | grep -vE '^Web/src/wasm/generated/' | grep -vE '\.test\.tsx?:' || true)
    if [[ -n "$web_hits" ]]; then
        echo "Network access outside Web/src/net/:"
        echo "$web_hits"
        status=1
    fi
fi

if [[ $status -eq 0 ]]; then
    echo "network gate check: ok"
fi
exit $status
