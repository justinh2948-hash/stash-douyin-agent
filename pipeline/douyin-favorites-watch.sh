#!/usr/bin/env bash
set -euo pipefail
source "$HATCH_HOOK_RUNTIME"
CLI="$HOME/workspace/douyin-cli/bin/douyin-open-cli"
SEEN="$HOME/workspace/douyin-cli/seen.json"
OUT="$(timeout 50 "$CLI" user favorites --count 20 2>/dev/null || true)"
if [ -z "$OUT" ]; then
  log "favorites_fetch_failed" '{}'
  silent "fetch failed" '{}'
  exit 0
fi
RESULT="$(printf '%s' "$OUT" | SEEN="$SEEN" python3 -c '
import json,os,sys
try:
    d=json.load(sys.stdin)
except Exception:
    print(json.dumps({"error":"parse"})); sys.exit()
s=str(d)
if "ItemInfo" not in s:
    print(json.dumps({"error":"no_items","hint":s[:200]})); sys.exit()
seen=set(json.load(open(os.environ["SEEN"])))
def find(o):
    if isinstance(o,dict):
        if "ItemInfo" in o: yield o
        for v in o.values(): yield from find(v)
    elif isinstance(o,list):
        for v in o: yield from find(v)
new=[]
for it in find(d):
    b=it["ItemInfo"]["BaseInfo"]
    i=str(b["Id"])
    if i not in seen:
        users=it.get("RelatedUserInfo",{})
        nick=next(iter(users.values()))["BaseInfo"]["Nickname"] if users else ""
        new.append({"id":i,"author":nick,"desc":(b.get("Desc") or "")[:80]})
known={x["id"] for x in new}
def find_ids(o):
    if isinstance(o,dict):
        if "ItemIds" in o:
            for x in o["ItemIds"]: yield str(x)
        for v in o.values(): yield from find_ids(v)
    elif isinstance(o,list):
        for v in o: yield from find_ids(v)
for i in find_ids(d):
    if i not in seen and i not in known:
        new.append({"id":i,"author":"","desc":"(图文作品，CLI 无详情，用 id 抓取)"})
print(json.dumps({"new":new},ensure_ascii=False))
')"
NEW_COUNT="$(printf '%s' "$RESULT" | python3 -c 'import json,sys; print(len(json.load(sys.stdin).get("new",[])))' 2>/dev/null || echo 0)"
ERR="$(printf '%s' "$RESULT" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("error",""))' 2>/dev/null || echo parse)"
if [ -n "$ERR" ]; then
  FLAG="$HATCH_HOOK_STATE_DIR/auth_warned"
  if [ ! -f "$FLAG" ]; then
    [ "$HATCH_HOOK_DRY_RUN" = "1" ] || touch "$FLAG"
    wake "douyin auth expired or favorites unavailable" "$RESULT"
  else
    silent "auth still unavailable" '{}'
  fi
  exit 0
fi
rm -f "$HATCH_HOOK_STATE_DIR/auth_warned"
if [ "$NEW_COUNT" -gt 0 ]; then
  if [ "$HATCH_HOOK_DRY_RUN" != "1" ]; then
    printf '%s' "$RESULT" | SEEN="$SEEN" python3 -c '
import json,os,sys
new=[x["id"] for x in json.load(sys.stdin).get("new",[])]
seen=json.load(open(os.environ["SEEN"]))
for i in new:
    if i not in seen: seen.append(i)
json.dump(seen,open(os.environ["SEEN"],"w"))
'
  fi
  wake "new douyin favorites" "$RESULT"
else
  silent "no new favorites" '{}'
fi