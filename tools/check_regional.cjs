const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const ts=require(path.join(__dirname,'../frontend/node_modules/typescript'));
const code=ts.transpileModule(fs.readFileSync(path.join(__dirname,'../frontend/src/regional.ts'),'utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const context={exports:{},Date,Intl,Number,String,Object,Error};vm.runInNewContext(code,context);const r=context.exports,assert=require('node:assert/strict');
process.env.TZ='Pacific/Honolulu';
assert(r.formatDateTime('2026-01-15T12:00:00Z').includes('13:00:00'));
assert(r.formatDateTime('2026-01-15T12:00:00Z').includes('MEZ'));
assert(r.formatDateTime('2026-07-15 12:00:00').includes('14:00:00'));
assert(r.formatDateTime('2026-07-15 12:00:00').includes('MESZ'));
assert.equal(r.instant('2026-07-15T12:00:00').getUTCHours(),12);
assert.equal(r.formatDateTime('invalid'),'—');
for(const region of [r.DEFAULT_REGIONAL,{country:'US',locale:'en-US',timezone:'America/New_York'},{country:'FR',locale:'fr-FR',timezone:'Europe/Paris'}]){
 const displayed=r.localInput('2026-12-23T12:34:00Z',region),parsed=r.parseLocalInput(displayed,region);
 assert.equal(parsed,region.country==='US'?'2026-12-23T07:34':'2026-12-23T13:34');
}
assert.throws(()=>r.parseLocalInput('31.02.2026, 12:00'));
assert.throws(()=>r.parseLocalInput('12/23/2026, 2:30 PM',{country:'US',locale:'en-US',timezone:'America/New_York'}));
const first=r.formatDateTime('2026-10-25T00:30:00Z'),second=r.formatDateTime('2026-10-25T01:30:00Z');assert(first.includes('MESZ')&&second.includes('MEZ'));
console.log('Regional formatting verified: winter/summer, UTC parsing independent of device timezone, DE/US/FR input, DST labels and invalid dates.');
