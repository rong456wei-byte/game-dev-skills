"""Compile the self-contained offline training model with Unity Mono. Does not open a project."""
from pathlib import Path
import argparse
import subprocess
import tempfile

base=Path(__file__).resolve().parents[1]
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--mono-dir",type=Path,required=True,help="Unity Editor/Data/MonoBleedingEdge")
p.add_argument("--out",type=Path,required=True,help="New writable directory")
p.add_argument("--runs",type=int,default=3,help="Runs per training scenario (1–100)")
a=p.parse_args()
if not 1<=a.runs<=100:
    p.error("每场景局数应为 1 到 100")
root=a.mono_dir.resolve()
mono=next((root/"bin"/name for name in ("mono.exe","mono") if (root/"bin"/name).is_file()),None)
compiler=root/"lib"/"mono"/"4.5"/"mcs.exe"
if not mono or not compiler.is_file():
    p.error("Mono 或 mcs.exe 不可用，请检查 Unity 安装路径")
target=a.out.resolve()
if target.exists():
    p.error("请选择尚不存在的输出目录")
sources=[base/"assets"/"unity"/name for name in ("GuideRun.cs","DemoGame.cs","Practice.cs")]
with tempfile.TemporaryDirectory(prefix="guide-demo-") as d:
    app=Path(d)/"Practice.exe"
    subprocess.run([str(mono),str(compiler),"-out:"+str(app),*map(str,sources)],check=True,cwd=d,timeout=60)
    target.mkdir(parents=True)
    subprocess.run([str(mono),str(app),str(a.runs)],check=True,cwd=target,timeout=180)
