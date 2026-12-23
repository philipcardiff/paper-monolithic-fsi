#!/bin/bash
#SBATCH -p main
#SBATCH -c 1
#SBATCH --mem=8G
#SBATCH -t 04:00:00
# Array task i runs line i of tasks.txt serially on the paper build (bceb6df05, category A).
E=/mnt/backup/sairam/paper-monolithic-fsi/runs/E35_density_map
. /mnt/backup/sairam/paper-monolithic-fsi/builds/env-dev.sh
export OMPI_MCA_hwloc_base_binding_policy=core
for v in $(env | grep -oE "^(SLURM_[A-Z_]+|PMIX_[A-Z_]+)" | grep -v SLURM_ARRAY_TASK_ID | grep -v SLURM_JOB_ID); do unset $v; done
mkdir -p $E/runs/${VARIANT:-archived}; line=$(sed -n "${SLURM_ARRAY_TASK_ID}p" $E/scripts/tasks.txt); id=${line%% *}
{ echo "date: $(date -Is) host: $(hostname) job: $SLURM_JOB_ID task: $SLURM_ARRAY_TASK_ID"
  echo "s4f_commit: $(git -C $S4F_ROOT rev-parse HEAD) dirty_files: $(git -C $S4F_ROOT status --short | wc -l)"
  echo "lib_sha256: $(sha256sum $FOAM_USER_LIBBIN/libsolids4FoamModels.so | cut -c1-16)"
  echo "wp3_setup_sha256: $(sha256sum $E/scripts/wp3_setup.py | cut -c1-16)"
  echo "task: $line"; grep Cpus_allowed_list /proc/self/status; } > $E/runs/${VARIANT:-archived}/$id.PROVENANCE.txt
$E/scripts/run_one.sh $line | tee -a $E/runs/${VARIANT:-archived}/$id.PROVENANCE.txt
