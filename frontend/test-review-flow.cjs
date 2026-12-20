const assert=require('node:assert/strict');
const ts=require('typescript'),fs=require('node:fs');
const source=ts.transpileModule(fs.readFileSync(__dirname+'/src/reviewFlow.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const mod={exports:{}};new Function('exports','module',source)(mod.exports,mod);
const {filteredRows,adjacentIndex,ratingProblem,reasonRequirement}=mod.exports;
const clinical=ts.transpileModule(fs.readFileSync(__dirname+'/src/clinical.ts','utf8'),{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022}}).outputText;
const helpers={};new Function('exports',clinical)(helpers);
assert.equal(helpers.labs('|Test|Value|Range|\n|---|---|---|\n|X|5|1-4|')[0].flag,'↑');
assert.equal(helpers.labs('[{"name":"X","value":-4,"range":"-3–0"}]')[0].flag,'↓');
assert.deepEqual(helpers.missingReferences('PMID: 123 [2] [1]','[1] PMID:123'),['[2]']);
const rules=[{id:'a'},{id:'b',condition:{parent:'a',op:'eq',value:'yes'}}];
assert.equal(mod.exports.visibleMetrics(rules,{a:{value:'no'}}).length,1);
assert.equal(mod.exports.visibleMetrics(rules,{a:{value:'yes'}}).length,2);
const tasks=[{review:{status:'completed'}},{review:{flag:true}},{review:{status:'completed'},disagreement:true,disagreement_resolved:true},{disagreement:true}];
assert.deepEqual(filteredRows(tasks,'unreviewed').map(t=>t.index),[1,3]);
assert.deepEqual(filteredRows(tasks,'flagged').map(t=>t.index),[1,3]);
assert.equal(adjacentIndex(filteredRows(tasks,'unreviewed'),1,1),3);
assert.equal(adjacentIndex(filteredRows(tasks,'unreviewed'),3,1),-1);
assert.equal(adjacentIndex([],0,1),-1);
const large=Array.from({length:10000},(_,index)=>({sample_id:String(index),response:'hidden',review:{flag:index%10===0}}));
assert.equal(filteredRows(large,'flagged').length,1000);
assert.equal(filteredRows(large,'all')[9999].response,undefined);
assert.equal(adjacentIndex(filteredRows(large,'all'),9998,1),9999);
const metric={id:'correctness',required:true,low_reason:true,scheme:{kind:'level',options:[{value:'1'},{value:'2'},{value:'3',reason_required:true}],allow_unknown:true}};
assert.ok(ratingProblem(metric,{}));
assert.ok(reasonRequirement(metric,'1'));
assert.ok(ratingProblem(metric,{value:'1',reason:''}));
assert.equal(ratingProblem(metric,{value:'1',reason:'依据'}),'');
assert.ok(ratingProblem(metric,{value:'3',reason:''}));
assert.equal(ratingProblem(metric,{value:'unknown'}),'');
assert.ok(ratingProblem(metric,{value:'na'}));
assert.ok(ratingProblem(metric,{value:'99',reason:'invalid'}));
const numeric={required:true,scheme:{kind:'numeric',min:0,max:5,step:0.5}};
assert.equal(ratingProblem(numeric,{value:0}),'');
assert.ok(ratingProblem(numeric,{value:0.3}));
console.log('PASS: filtering, resolved flags, navigation bounds, dynamic reasons, allowed options and numeric validation');

assert.deepEqual(filteredRows([
  {review:{flag:true},revised_review:{flag:false}},
  {review:{flag:false},revised_review:{flag:true}}
], 'flagged').map(row=>row.index),[1]);
