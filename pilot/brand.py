from pathlib import Path
import sys
desktop=Path(__file__).resolve().parent.parent/"t3code/apps/desktop"
app=Path(sys.argv[1])
version=sys.argv[2]
# Bind these substitutions to the verified upstream build. Fail closed on layout drift.
main=app/"apps/desktop/dist-electron/main.cjs"
code=main.read_text("utf8")
def replace_once(old,new):
    global code
    if code.count(old)!=1:
        raise ValueError("Desktop build drift: "+old)
    code=code.replace(old,new)
replace_once('input.isPackaged && input.platform === "win32" ? path.join(input.resourcesPath, "server.asar") : appRoot','appRoot')
replace_once('baseName: APP_BASE_NAME,\n\t\tstageLabel,', 'baseName: "T3 Code Pilot",\n\t\tstageLabel,')
replace_once('displayName: `${APP_BASE_NAME} (${stageLabel})`',f'displayName: "T3 Code Pilot {version}"')
replace_once('if (!environment.isPackaged || (yield* exists(firstLaunchMarker))) return;', 'return; // no global CLI installation in Pilot')
replace_once('const appDataDirectory = input.platform === "win32" ?', 'const appDataDirectory = input.platform === "win32" ? path.resolve(process.env.T3CODE_HOME, "../../..", "browser") : input.platform === "win32" ?')
replace_once('electron.app.setAsDefaultProtocolClient(options.renderer.scheme);','void 0; // Pilot never claims the system protocol')
replace_once('const DEFAULT_DESKTOP_BACKEND_PORT = 3773;', 'const DEFAULT_DESKTOP_BACKEND_PORT = 28473;')
replace_once('if (!environment.isPackaged) return yield* fail("The t3 command needs an installed app.");','return yield* fail("Global CLI changes are disabled in Pilot.");')
for command in ("uninstall","addToPath"):
    start='const '+command+' = gen(function* () {'
    replace_once(start,start+' return yield* fail("Global CLI changes are disabled in Pilot.");')
main.write_text(code,"utf8")
preload=main.parent/"preload.cjs"
bridge='electron.contextBridge.exposeInMainWorld("desktopBridge", {'
content=preload.read_text("utf8")
if content.count(bridge)!=1: raise ValueError("Pilot bridge changed")
preload.write_text(content.replace(bridge,bridge+'recycleProject: input => electron.ipcRenderer.invoke("pilot:recycle-project", input),'),"utf8")
cache=main.parent/"compileCache.cjs"
text=cache.read_text("utf8")
if text.count('"t3code", "compile-cache"')!=1: raise ValueError("compile cache drift")
cache.write_text(text.replace('"t3code", "compile-cache"','"T3CodePilot", "compile-cache"'),"utf8")
