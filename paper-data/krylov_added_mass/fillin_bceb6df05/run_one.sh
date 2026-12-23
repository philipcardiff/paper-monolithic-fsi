#!/bin/bash
# Xenosim port of paper-data/krylov_added_mass/fillin/run_one.sh (Philip, 6 Dec 2026): same setup logic
# (wp3_setup.py from manuscript commit e7c022f, DT= and FD= edits verbatim), build = bceb6df05 tutorials and binaries.
# Usage (inside a 1-core Slurm job, after sourcing builds/env-dev.sh): run_one.sh <id> <ring|coll> <args...> [DT=..] [FD=yes]
E=/mnt/backup/sairam/paper-monolithic-fsi/runs/E35_density_map
P=$E/scripts
# VARIANT=archived: tutorials of 6799cb75a (the fill-in build) + only the keys bceb6df05 requires;
# VARIANT=tutorial: tutorials of bceb6df05 as committed (AMI, forceBalanced, FD block default)
VARIANT=${VARIANT:-archived}
case $VARIANT in archived) export QM_ROOT=$E/qmroot_6799;; tutorial) export QM_ROOT=$E/qmroot_bceb;; *) echo bad variant; exit 1;; esac
export WP3_POST_618=yes
id=$1; kind=$2; shift 2
extra=""; args=()
for a in "$@"; do case "$a" in DT=*|FD=*) extra="$extra $a";; *) args+=("$a");; esac; done
d=$E/runs/$VARIANT/$id; mkdir -p $E/runs/$VARIANT
python3 -I $P/wp3_setup.py $kind $d "${args[@]}" > $E/runs/$VARIANT/$id.setup.log 2>&1 || { echo "$id setup-failed"; exit 0; }
for e in $extra; do
  case $e in
    DT=*) dt=${e#DT=}; python3 -I - $d $dt <<'PY'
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
    FD=yes) : ;;  # handled below
  esac
done
# Solid block chosen explicitly (bceb6df05 tutorial default is FD; 6799cb75a default compact) and build-required keys
fp=$d/constant/fsiProperties.monolithic; ff=$d/constant/fluid/fluidProperties.monolithic
want=compact; case " $extra " in *" FD=yes "*) want=colouredFiniteDifference;; esac
python3 -I - $fp $ff $want <<'PY2'
import re,sys
fp,ff,want=sys.argv[1:]
s=open(fp).read()
s=re.sub(r"^\s*solidJacobian\s+\w+;\n","",s,flags=re.M)
s,n=re.subn(r"(NewtonQuasiMonolithicCoeffs\s*\{)",r"\1\n    solidJacobian "+want+";",s); assert n==1
open(fp,"w").write(s)
t=open(ff).read()
t=re.sub(r"^\s*(forceImplicitFlux|fluidFluxExtrapolationAlgorithm1)\s+\w+;\n","",t,flags=re.M)
if not re.search(r"^\s*momentumBalanceWallPressure\s",t,flags=re.M):
    t,n=re.subn(r"(newtonIcoFluidCoeffs\s*\{\n)",r"\1    momentumBalanceWallPressure yes;\n",t); assert n==1
open(ff,"w").write(t)
PY2
mkdir -p $d/bin; export FOAM_USER_APPBIN=$d/bin PATH=$d/bin:$PATH
cd $d; t0=$(date +%s)
perl -e 'alarm shift; exec @ARGV' 14400 $(cat wp3_cmd) > log.Allrun 2>&1; rc=$?
echo "$id rc=$rc wall=$(( $(date +%s)-t0 ))s poiseuille=$(grep -c 'setPoiseuilleFlow' log.Allrun 2>/dev/null) end=$(grep -a '^Time = ' log.solids4Foam 2>/dev/null | tail -1)"
