const {test} = require("node:test");
const assert = require("node:assert/strict");
const {DatabaseSync}=require("node:sqlite");
const fs=require("node:fs");
const path=require("node:path");
const {recycle}=require("./recycle.cjs");
function fixture() {
  const base=fs.mkdtempSync(path.join(__dirname,"../.sandbox/recycle-test-"));
  const state=path.join(base,"userdata");
  const root=path.join(base,"projects","Small Sample");
  fs.mkdirSync(state);
  fs.mkdirSync(root,{recursive:true});
  fs.writeFileSync(path.join(root,"sample.txt"),"test");
  fs.writeFileSync(path.join(state,"environment-id"),"pilot");
  const db = new DatabaseSync(path.join(state,"statev2.sqlite"));
  db.exec(`CREATE TABLE projection_projects(project_id,title,workspace_root,deleted_at);
    CREATE TABLE orchestration_v2_projection_threads(project_id,thread_id,deleted_at,payload_json);
    CREATE TABLE orchestration_v2_projection_runs(thread_id,status);
    CREATE TABLE project_ownership_members(project_id,logical_id);
    CREATE TABLE project_ownership(logical_id,record);`);
  db.prepare("INSERT INTO projection_projects VALUES('a','Sample',?,NULL)").run(root);
  const input={id:"a",environmentId:"pilot",root};
  const run=(confirm,trash=()=>assert.fail("unexpected trash"))=>recycle(state,input,path.join(base,"sandbox"),confirm,trash);
  return {run,db,input,base,root};
}
test("cancel keeps the source, including local edits",async()=>{
 const {run,root,db}=fixture();
 assert.equal(await run(()=>false),false);
 assert.ok(fs.existsSync(path.join(root,"sample.txt")));
 db.close();
});
test("accept moves only the validated project",async()=>{
 const {run,base,root,db}=fixture();
 assert.ok(await run(()=>true,p=>{assert.equal(p,root);fs.renameSync(p,path.join(base,"recycled"));}));
 assert.ok(fs.existsSync(path.join(base,"recycled","sample.txt")));
 db.close();
});
test("rejects wrong host, stale path and another project inside",async()=>{
 const {run,db,input,root}=fixture();
 input.environmentId="other";
 await assert.rejects(run(()=>true),/local project changed/);
 input.environmentId="pilot";
 input.root=path.dirname(root);
 await assert.rejects(run(()=>true),/local project changed/);
 input.root=root;
 db.prepare("INSERT INTO projection_projects VALUES('b','Other',?,NULL)").run(path.join(root,"nested"));
 await assert.rejects(run(()=>true),/overlaps/);
 db.close();
});
test("rechecks queued work and directory identity after confirmation",async()=>{
 const {run,db,base,root}=fixture();
 await assert.rejects(run(()=>{db.exec("INSERT INTO orchestration_v2_projection_threads VALUES('a','thread',NULL,'{}');INSERT INTO orchestration_v2_projection_runs VALUES('thread','queued')");return true}),/active and queued/);
 db.exec("UPDATE orchestration_v2_projection_runs SET status='completed'");
 await assert.rejects(run(()=>{fs.renameSync(root,path.join(base,"original"));fs.mkdirSync(root);return true}),/folder changed/);
 db.close();
});
test("refuses a protected root and a linked workspace",async()=>{
 const {run,db,input}=fixture();
 db.exec("INSERT INTO project_ownership_members VALUES('a','p');INSERT INTO project_ownership VALUES('p',json_object('members',json_array('a','b')))");
 await assert.rejects(run(()=>true),/linked workspaces/);
 input.root=require("node:os").homedir();
 db.prepare("UPDATE projection_projects SET workspace_root=?").run(input.root);
 await assert.rejects(run(()=>true),/protected/);
 db.close();
});
test("a missing managed folder requires confirmation without touching another folder",async()=>{
  const {run,db,base,root}=fixture();
  fs.renameSync(root,path.join(base,"already-recycled"));
  assert.equal(await run(info=>{assert.equal(info.missing,true);return false}),false);
  assert.equal(await run(info=>info.missing),true);
  await assert.rejects(run(()=>{fs.mkdirSync(root);return true}),/folder changed/);
  db.close();
});
test("transient Windows sharing failures retry without another confirmation",async()=>{
  const {run,db,base}=fixture();
  let attempts=0,confirmed=0;
  assert.equal(await run(()=>++confirmed===1,p=>{
    if (++attempts===1) throw Object.assign(Error("locked"),{code:"EBUSY"});
    fs.renameSync(p,path.join(base,"recycled"));
  }),true);
  assert.equal(attempts,2);
  assert.equal(confirmed,1);
  db.close();
});
test("a retry never touches a replacement folder or a project that started working",async()=>{
  const {run,db}=fixture();
  let attempts=0;
  await assert.rejects(run(()=>true,()=>{
    attempts++;
    db.exec("INSERT INTO orchestration_v2_projection_threads VALUES('a','thread',NULL,'{}');INSERT INTO orchestration_v2_projection_runs VALUES('thread','running')");
    throw Object.assign(Error("locked"),{code:"EBUSY"});
  }),/active and queued/);
  assert.equal(attempts,1);
  db.close();
});
test("never reports success if Windows leaves the folder in place",async()=>{
  const {run,db}=fixture();
  await assert.rejects(run(()=>true,()=>{}),/still present/);
  db.close();
});
test("shutdown can finish before confirmation without stopping a running agent",async()=>{
 const {run,db}=fixture();
 db.exec("INSERT INTO orchestration_v2_projection_threads VALUES('a','agent',NULL,'{}');INSERT INTO orchestration_v2_projection_runs VALUES('agent','running')");
 let stopped=false;
 setTimeout(()=>{db.exec("UPDATE orchestration_v2_projection_runs SET status='interrupted'");stopped=true},100);
 assert.equal(await run(()=>{assert.ok(stopped);return false}),false);
 db.close();
});
test("ongoing work never reaches confirmation",async()=>{
 const {run,db}=fixture();
 db.exec("INSERT INTO orchestration_v2_projection_threads VALUES('a','agent',NULL,'{}');INSERT INTO orchestration_v2_projection_runs VALUES('agent','running')");
 await assert.rejects(run(()=>assert.fail("unexpected confirmation")),/Leaving the dashboard/);
 db.close();
});
