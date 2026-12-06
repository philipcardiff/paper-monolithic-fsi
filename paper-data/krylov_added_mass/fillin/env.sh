source ~/bin/load-openfoam v2512
export WM_PROJECT_USER_DIR=/Volumes/OpenFOAM/philipc-v2512/claude-runs/s4f-pr788
export FOAM_USER_APPBIN=$WM_PROJECT_USER_DIR/platforms/$WM_OPTIONS/bin
export FOAM_USER_LIBBIN=$WM_PROJECT_USER_DIR/platforms/$WM_OPTIONS/lib
export PATH=$FOAM_USER_APPBIN:$PATH
export DYLD_LIBRARY_PATH=$FOAM_USER_LIBBIN:$DYLD_LIBRARY_PATH
export SOLIDS4FOAM_ROOT=/Volumes/OpenFOAM/philipc-v2512/claude-runs/s4f-pr788
