"""Docker build step: llama.cpp at Maya's pinned commit, then the engine for sm_86 through maya.py's own compile_engine (so build/MAYA-BUILD.json is the stamp maya.py expects).
os.cpu_count is patched so compile_engine picks BUILD_JOBS/2 jobs (nvcc needs 2-4 GB per job and the host is shared with a live service)."""
import os, sys
sys.path.insert(0, "/opt/maya"); sys.path.insert(0, "/opt/maya/tools")
os.cpu_count = lambda: int(os.environ["BUILD_JOBS"])
import setup as S
import maya as M
llama = S.get_llama_cpp()
meta = M.compile_engine([86], [0], "/usr/local/cuda/bin/nvcc", None, llama, S.source_hash(S.ENGINE_SOURCES))
assert meta and M.EXE.exists(), "engine build failed"
print("engine:", M.EXE, meta)
