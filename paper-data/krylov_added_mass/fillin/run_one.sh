#!/bin/bash
# run_one.sh <id> <ring|coll> <wp3_setup args...> [-- DT=<dt> | FD=yes]
# Fill-in runs for the Krylov / added-mass analysis (6 Dec 2026), solids4foam 6799cb75a (= qm-paper-2026-11 for default options).
W=/Volumes/OpenFOAM/philipc-v2512/claude-runs/krylov-added-mass/fillin
P=/Volumes/OpenFOAM/philipc-v2512/claude-runs/prerun671/scripts
source $W/env.sh >/dev/null 2>&1
export QM_ROOT=$W/qmroot WP3_POST_618=yes
export OMPI_MCA_hwloc_base_binding_policy=none PRTE_MCA_hwloc_default_binding_policy=none
id=$1; kind=$2; shift 2
extra=""; args=()
for a in "$@"; do case "$a" in DT=*|FD=*) extra="$extra $a";; *) args+=("$a");; esac; done
d=$W/runs/$id
python3 $P/wp3_setup.py $kind $d "${args[@]}" > $W/runs/$id.setup.log 2>&1 || { echo "$id setup-failed"; exit 0; }
for e in $extra; do
  case $e in
    DT=*) dt=${e#DT=}; python3 - $d $dt <<'PY'
import json,re,sys
d,dt=sys.argv[1],float(sys.argv[2])
m=json.load(open(d+"/wp3_case.json")); end=m["periods"]*2*3.141592653589793/m["omega_exact"]
p=d+"/system/controlDict"; s=open(p).read()
s,n1=re.subn(r"^(\s*deltaT\s+)[^;]+;",lambda k:k.group(1)+repr(dt)+";",s,flags=re.M)
s,n2=re.subn(r"^(\s*endTime\s+)[^;]+;",lambda k:k.group(1)+repr(end)+";",s,flags=re.M)
assert n1==1 and n2==1,(n1,n2); open(p,"w").write(s)
m["deltaT"]=dt; m["fixed_dt_override"]=True; m["end_time"]=end; m["n_steps"]=round(end/dt)
json.dump(m,open(d+"/wp3_case.json","w"),indent=1)
PY
    ;;
    FD=yes) f=$(ls $d/constant/fsiProperties.monolithic 2>/dev/null || ls $d/constant/fsiProperties); python3 - $f <<'PY'
import re,sys
p=sys.argv[1]; s=open(p).read()
s,n=re.subn(r"(NewtonQuasiMonolithicCoeffs\s*\{)",r"\1\n    solidJacobian colouredFiniteDifference;",s)
assert n==1,n; open(p,"w").write(s)
PY
    ;;
  esac
done
mkdir -p $d/bin; export FOAM_USER_APPBIN=$d/bin PATH=$d/bin:$PATH
cd $d; t0=$(date +%s)
perl -e 'alarm shift; exec @ARGV' 14400 $(cat wp3_cmd) > log.Allrun 2>&1; rc=$?
echo "$id rc=$rc wall=$(( $(date +%s)-t0 ))s poiseuille=$(grep -c 'setPoiseuilleFlow' log.Allrun 2>/dev/null) end=$(grep -a '^Time = ' log.solids4Foam 2>/dev/null | tail -1)"
