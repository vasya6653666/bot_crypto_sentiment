#!/bin/bash
# Тестовый прогон новых эндпоинтов API. Запускать после перезапуска crypto-api.
set -e
TOKEN=$(curl -s -X POST http://127.0.0.1:47821/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"AdminPassword2026!"}' \
  | python3 -c "import json,sys; print(json.load(sys.stdin)['accessToken'])")

api() { curl -s "http://127.0.0.1:47821$1" -H "Authorization: Bearer $TOKEN"; }

echo "=== /sources ==="
api "/api/v1/sources" | python3 -m json.tool | head -40

echo ""
echo "=== /sources/dexscreener/probe ==="
curl -s -X POST "http://127.0.0.1:47821/api/v1/sources/dexscreener/probe" -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

echo ""
echo "=== /subscribers ==="
api "/api/v1/subscribers?pageSize=5" | python3 -m json.tool | head -40

echo ""
echo "=== /subscribers/stats ==="
api "/api/v1/subscribers/stats" | python3 -m json.tool

echo ""
echo "=== /settings/strategy ==="
api "/api/v1/settings/strategy" | python3 -m json.tool

echo ""
echo "=== /settings/ai ==="
api "/api/v1/settings/ai" | python3 -m json.tool

echo ""
echo "=== /settings/notifier ==="
api "/api/v1/settings/notifier" | python3 -m json.tool

echo ""
echo "=== /settings/sources ==="
api "/api/v1/settings/sources" | python3 -m json.tool

echo ""
echo "=== /settings/solana ==="
api "/api/v1/settings/solana" | python3 -m json.tool

echo ""
echo "=== /settings/system ==="
api "/api/v1/settings/system" | python3 -m json.tool

echo ""
echo "=== /settings/ai/prompt ==="
api "/api/v1/settings/ai/prompt" | python3 -c "import json,sys; r=json.load(sys.stdin); print('versionNumber:', r.get('versionNumber'), 'isActive:', r.get('isActive'), 'len:', len(r.get('systemPrompt') or ''), 'modelName:', r.get('modelName'))"
