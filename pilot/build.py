"""Build an independent Windows Electron folder from verified desktop + server outputs."""
import hashlib, json, os, re, shutil, sys
from pathlib import Path
from PIL import Image, ImageDraw
HERE = Path(__file__).resolve().parent
repo = HERE.parent / "t3code"
desktop, server = repo/"apps/desktop", repo/"apps/server"
base = Path(os.environ["LOCALAPPDATA"])/"T3CodePilot"
version = sys.argv[1]
if not re.fullmatch(r"\d+\.\d+\.\d+",version):
    raise ValueError("Use major.minor.patch")
target = base/"qa"/version
target.mkdir(parents=True)
resources = target/"resources"
app = resources/"app"
shutil.copytree(desktop/"node_modules/electron/dist",target,dirs_exist_ok=True,
                ignore=shutil.ignore_patterns("default_app.asar"))
(target/"electron.exe").rename(target/"T3 Code Pilot.exe")
app.mkdir()
(app/"package.json").write_text(json.dumps(dict(name="t3-code-pilot",productName="T3 Code Pilot",main="boot.cjs",version=version)))
shutil.copyfile(HERE/"boot.cjs",app/"boot.cjs")
shutil.copyfile(HERE/"recycle.cjs",app/"recycle.cjs")
(app/"pilot-paths.json").write_text(json.dumps({"sandbox":str(HERE.parent/".sandbox")}))
def source_hash(src):
    h=hashlib.sha256()
    for f in sorted(src.rglob("*")):
        if f.is_file() and f.suffix!=".map" and ".vite" not in f.parts:
            h.update(f.relative_to(src).as_posix().encode())
            h.update(hashlib.sha256(f.read_bytes()).digest())
    return h.hexdigest()
outputs={}
for src in (desktop/"dist-electron",server/"dist"):
    before=source_hash(src)
    shutil.copytree(src,app/src.relative_to(repo),ignore=shutil.ignore_patterns("*.map",".vite"))

    if before != source_hash(src) or before != source_hash(app/src.relative_to(repo)):
        raise ValueError("Bundle changed during snapshot")
    outputs[src.name]=before
import subprocess
subprocess.run([sys.executable,HERE/"brand.py",app,version],check=True)
main=app/"apps/desktop/dist-electron/main.cjs"
icon=Image.new("RGBA",(256,256))
draw=ImageDraw.Draw(icon)
draw.rounded_rectangle((4,4,252,252),radius=60,fill="#133745")
draw.polygon([(45,118),(213,42),(142,216),(119,142),(184,71),(101,130)],fill="#65f5c4")
icon.save(resources/"icon.ico",sizes=[(16,16),(32,32),(48,48),(64,64),(128,128),(256,256)])
icon.save(resources/"icon.png")

# Snapshot pnpm's dependency graph as regular files. No links to the live checkout.
copied={}
def package(name,start,consumer,optional=False):
    for parent in (start,*start.parents):
        src=parent/"node_modules"/name
        if (src/"package.json").is_file():
            break
        if parent==repo:
            if optional or name=="@base-org/account": return
            if name.startswith("@") and "clerk-js" in str(start):
                print("Omitted upstream Clerk dependency",name)
                return
            raise FileNotFoundError(name+" from "+str(start))
    else: raise FileNotFoundError(name)
    src=src.resolve()
    dest=app/"node_modules"/name
    if dest in copied and copied[dest]!=src:
        dest=consumer/"node_modules"/name
    if dest in copied:
        if copied[dest]!=src: raise ValueError("Dependency conflict "+name)
        return
    copied[dest]=src
    shutil.copytree(src,dest,ignore=shutil.ignore_patterns("node_modules",".git","*.map"))
    meta=json.loads((src/"package.json").read_text("utf8"))
    for dep in set(meta.get("dependencies",{}))|set(meta.get("optionalDependencies",{}))|(set(meta.get("peerDependencies",{})) & {"react","react-dom"}):
        package(dep,src,dest,dep not in meta.get("dependencies",{}) or dep in meta.get("optionalDependencies",{}))
for project in (desktop,server):
    meta=json.loads((project/"package.json").read_text("utf8"))
    for dep in meta["dependencies"]:
        if dep in {"electron","@effect/platform-node"} or dep.startswith("@t3tools/"): continue
        if project==desktop or dep.startswith(("@cursor/","@anthropic-ai/","@ff-labs/","@yuuang/","@breezystack/")) or dep in {"koffi","ffi-rs","node-pty","onnxruntime-node","playwright-core","speech-rule-engine","transcribe-cpp","undici","zod","effect"}:
            package(dep,project,app/project.relative_to(repo))
for item in target.rglob("*"):
    if item.is_symlink() or getattr(item,"is_junction",lambda:False)():
        raise ValueError(item)
digest=hashlib.sha256(main.read_bytes()).hexdigest()
(target/"build.json").write_text(json.dumps(dict(version=version,desktop=digest,inputs=outputs,dependencies=len(copied))))
print(target,len(copied))
