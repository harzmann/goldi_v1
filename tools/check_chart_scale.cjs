const fs=require('node:fs'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict');
const ts=require(path.resolve('frontend/node_modules/typescript'));
const js=ts.transpileModule(fs.readFileSync('frontend/src/chartScale.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const exportsObject={};vm.runInNewContext(js,{exports:exportsObject,Intl,Number,Math,Array,Object});
const {makeYScale}=exportsObject;
for(const values of [[9.98,10.5,11.34],[12.5,12.5],[0,0],[-20,-5,2],[-8,-8],[12.5001,12.5003],[1e-7,1.3e-7],[1e8,1.2e8]]){
 const s=makeYScale(values);assert(s&&s.upper>s.lower&&s.step>0);
 assert(s.lower<=Math.min(...values)&&s.upper>=Math.max(...values));
 assert(s.ticks.length>=2&&s.ticks.length<=11);
 assert.equal(new Set(s.ticks.map(s.format)).size,s.ticks.length,'Axis labels must remain distinct');
 assert(s.ticks.every((t,i)=>!i||t>s.ticks[i-1]));
}
assert.equal(makeYScale([]),null);assert.equal(makeYScale([NaN,Infinity]),null);
assert(makeYScale([1.1,1.9]).format(1.5).includes(','));
console.log('Chart scale verified: temperatures, constant voltage, zero, negatives, narrow/small/large ranges and German number formatting');
