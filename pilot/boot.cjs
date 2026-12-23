// This entry point is shipped only in the offline Windows pilot.
const {app} = require("electron");
const fs = require("node:fs");
const path = require("node:path");
const base = path.resolve(process.env.LOCALAPPDATA, "T3CodePilot");
const root = path.dirname(process.execPath);
const channel = path.dirname(root);
// Windows launchers can normalize executable casing. Match the entire channel
// directory using Windows path semantics, never just a directory prefix.
const inChannel = name => path.win32.relative(path.join(base, name), channel) === "";
const qa = inChannel("qa");
if (!qa && !inChannel("builds")) throw Error("Invalid pilot installation");
const profile = path.join(base, qa ? "smoke" : "profile");
const installed = require("./package.json").version;
if (path.basename(root) !== installed) throw Error("Unexpected pilot build directory");
const marker = path.join(profile,"pilot-version.txt");
if (fs.existsSync(marker)) {
  const previous=fs.readFileSync(marker,"utf8").trim();
  if (!/^\d+\.\d+\.\d+$/.test(previous) || installed.localeCompare(previous,"en",{numeric:true})<0) {
    throw Error("Restore a verified compatible profile before launching an older pilot.");
  }
}
const home = path.join(profile, "T3-Improvements", "pilot-i", "state");
for (const key of Object.keys(process.env)) {
  if (/^(T3CODE_|VITE_)/i.test(key)) delete process.env[key];
}
Object.assign(process.env, {
  T3CODE_PILOT_PAIRING:process.argv.length === 2 && process.argv[1] === "--pilot-pairing" ? "1" : "0",
  T3CODE_LOCAL_PILOT:"1", T3CODE_HOME:home, T3CODE_DISABLE_AUTO_UPDATE:"1",
  T3CODE_DESKTOP_APP_USER_MODEL_ID:qa ? "local.t3.pilot.qa" : "local.t3.pilot",
  T3CODE_HOST:"127.0.0.1", T3CODE_DESKTOP_KEEP_OTHER_DEV_APPS:"1"
});
const data = path.join(profile,"browser","t3code-v2");
fs.mkdirSync(data,{recursive:true});
app.setPath("userData",data);
if (!app.requestSingleInstanceLock({pilotBuild:installed})) {
  require("electron").dialog.showErrorBox("T3 Code Pilot","Close the running Pilot before starting another build.");
  app.exit(0);
} else {
app.setPath("sessionData",data);
const state = path.join(home,"userdata");
fs.mkdirSync(state,{recursive:true});
for (const [file, defaults] of Object.entries({
  "settings.json":{defaultRuntimeMode:"approval-required"},
  "client-settings.json":{projectDashboardEnabled:true,onboardingCompletedAt:new Date().toISOString(),labsWarningAccepted:true,githubStarPromptDismissed:true}
})) {
  const dest = path.join(state,file);
  if (!fs.existsSync(dest)) fs.writeFileSync(dest,JSON.stringify(defaults),{flag:"wx"});
}
fs.writeFileSync(marker,installed);
require("./recycle.cjs").install(state,require("./pilot-paths.json").sandbox);
require("./apps/desktop/dist-electron/boot.cjs");
}
