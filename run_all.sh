#!/bin/bash
# Usage: ./run_all.sh TAG  -> static tests + benchmark + master score
set -u
cd "$(dirname "$0")"
TAG=$1; shift
PY=${PY:-.venv/bin/python}
OUT=$($PY -m pytest tests -q -p no:cacheprovider 2>&1 | tail -1)
P=$(echo "$OUT" | grep -oE '[0-9]+ passed' | grep -oE '[0-9]+' || echo 0)
F=$(echo "$OUT" | grep -oE '[0-9]+ failed' | grep -oE '[0-9]+' || echo 0)
echo "STATIC: $OUT"
$PY tests/bench/run_bench.py --tag "$TAG" "$@" | tail -6
$PY - "$TAG" "$P" "$F" <<'PY'
import json,sys
tag,p,f=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
path=f"tests/bench/results/{tag}.json"
d=json.load(open(path))
static=p/max(1,p+f)
d["static"]={"passed":p,"failed":f,"rate":round(static,4)}
a=d["aggregate"]
d["master"]=round(100*(0.2*static+0.8*a["all"]["score"]),2)
json.dump(d,open(path,"w"),indent=2,ensure_ascii=False)
print(f"MASTER={d['master']} static={static:.3f} train={a['train']['score']} holdout={a.get('holdout',{}).get('score')} saving={a['all']['token_saving']}")
PY
