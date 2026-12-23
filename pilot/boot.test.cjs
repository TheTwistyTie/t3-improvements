const test = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path").win32;
const vm = require("node:vm");
const source = require("node:fs").readFileSync(path.join(__dirname, "boot.cjs"), "utf8");

function launch(directory, version = "0.1.6", args = []) {
  const env = { LOCALAPPDATA: "C:\\Users\\Tester\\AppData\\Local" };
  const execPath = path.join(directory, version, "T3 Code Pilot.exe");
  const app = { setPath() {}, requestSingleInstanceLock: () => true };
  const modules = {
    electron: { app },
    "node:fs": { existsSync: () => false, mkdirSync() {}, writeFileSync() {} },
    "node:path": path,
    "./package.json": { version: "0.1.6" },
    "./recycle.cjs": {install() {}},
    "./pilot-paths.json": {sandbox:"sandbox"},
    "./apps/desktop/dist-electron/boot.cjs": {},
  };
  vm.runInNewContext(source, {
    process: { env, execPath, argv: [execPath, ...args] },
    require(name) {
      assert.ok(Object.hasOwn(modules, name), name);
      return modules[name];
    },
  });
  return env;
}

const base = "C:\\Users\\Tester\\AppData\\Local\\T3CodePilot";
for (const [channel, profile] of [["builds", "profile"], ["qa", "smoke"]]) {
  test(channel + " stays isolated with normalized executable casing", () => {
    const directory = path.join(base, channel);
    const expected = path.join(base, profile, "T3-Improvements", "pilot-i", "state");
    assert.equal(launch(directory).T3CODE_HOME, expected);
    assert.equal(launch(directory.toLowerCase()).T3CODE_HOME, expected);
  });
}
test("rejects sibling, nested, wrong-drive and mismatched version paths", () => {
  for (const folder of ["builds-other", "qa\\nested", "builds\\nested"]) {
    assert.throws(() => launch(path.join(base, folder)), /Invalid pilot installation/);
  }
  assert.throws(() => launch(path.join(base.replace("C:", "D:"), "builds")), /Invalid pilot/);
  assert.throws(() => launch(path.join(base, "builds"), "0.1.5"), /Unexpected pilot build/);
});

test("remote pairing needs an explicit standalone launch, never a deep link", () => {
  const dir = path.join(base, "builds");
  assert.equal(launch(dir).T3CODE_PILOT_PAIRING, "0");
  assert.equal(launch(dir, undefined, ["--pilot-pairing"]).T3CODE_PILOT_PAIRING, "1");
  assert.equal(launch(dir, undefined, ["t3://open", "--pilot-pairing"]).T3CODE_PILOT_PAIRING, "0");
});
