<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {useWorkspace} from './useWorkspace'
import {visibleMetrics} from './reviewFlow'
type Obj=Record<string,any>
const {current,taskList,lang,api,action,busy,page,notify}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const record=computed(()=>current.value!)
const path=computed(()=>'/projects/'+record.value.id)
const fast=ref(record.value.fast_seconds||0)
const draftCases=ref<Obj[]>([])
const pickedTask=ref('')
const json=ref('')
const answers=ref<Obj[]>([])
const feedback=ref<Obj[]>([])

function emptyRatings():Obj{
 return Object.fromEntries((record.value.metrics||[]).map((m:Obj)=>[m.id,{value:['multi','rubric'].includes(m.scheme.kind)?[]:'',reason:''}]))
}
function normalizeCase(item:Obj):Obj{
 const ratings=emptyRatings()
 for(const m of record.value.metrics||[]){
  const saved=item.ratings?.[m.id]
  if(saved!==undefined)ratings[m.id]={value:saved.value??(['multi','rubric'].includes(m.scheme.kind)?[]:''),reason:saved.reason||''}
 }
 return {question:item.question||'',response:item.response||'',explanation:item.explanation||'',ratings}
}
watch(()=>record.value.id,()=>{
 fast.value=record.value.fast_seconds||0
 draftCases.value=(record.value.calibration||[]).map(normalizeCase)
 answers.value=(record.value.calibration||[]).map(()=>({}))
 feedback.value=[]
},{immediate:true})

const cases=computed<Obj[]>(()=>record.value.calibration||[])
const metricTitle=(m:Obj)=>lang.value==='en'?(m.name_en||m.name):m.name
function optionLabel(m:Obj,val:any){
 if(val===undefined||val===null||val==='')return '—'
 const find=(v:any)=>m.scheme?.options?.find((o:Obj)=>String(o.value)===String(v))?.label??String(v)
 return Array.isArray(val)?val.map(find).join('、'):find(val)
}
function addBlank(){
 if(draftCases.value.length>=10)return
 draftCases.value.push(normalizeCase({question:'',response:'',explanation:''}))
}
function addFromTask(){
 const found=taskList.value.find(t=>t.id===pickedTask.value)
 if(!found||draftCases.value.length>=10)return
 const existing=found.revised_review?.ratings||found.review?.ratings||{}
 draftCases.value.push(normalizeCase({question:found.question,response:found.response,explanation:found.review?.notes||'',ratings:existing}))
 pickedTask.value=''
}
function toggleDraftMulti(item:Obj,mid:string,val:string){
 const cur=Array.isArray(item.ratings[mid].value)?[...item.ratings[mid].value]:[]
 item.ratings[mid].value=cur.includes(val)?cur.filter(v=>v!==val):[...cur,val]
}
function importJson(){
 try{
  const parsed=JSON.parse(json.value)
  if(!Array.isArray(parsed))throw Error()
  draftCases.value=parsed.slice(0,10).map(normalizeCase)
  json.value=''
 }catch{notify(label('JSON 格式无效，请输入校准题数组','Invalid JSON array'))}
}
const countInvalid=computed(()=>draftCases.value.length>0&&(draftCases.value.length<3||draftCases.value.length>10))
function save(clear=false){
 action(async()=>{
  const payload:Obj={fast_seconds:fast.value}
  if(!record.value.locked){
   const list=clear?[]:draftCases.value
   if(list.length||clear||record.value.calibration?.length)payload.calibration=list
  }
  current.value=await api(path.value,{method:'PATCH',body:JSON.stringify(payload)})
  draftCases.value=(current.value!.calibration||[]).map(normalizeCase)
  answers.value=(current.value!.calibration||[]).map(()=>({}))
  feedback.value=[]
  notify(label('校准与质控配置已保存','Calibration settings saved'))
 })
}
function pickPractice(caseIndex:number,metric:Obj,val:any){
 if(feedback.value.length)return
 const multi=['multi','rubric'].includes(metric.scheme.kind)
 const prev=answers.value[caseIndex][metric.id]?.value
 if(multi){
  const list=Array.isArray(prev)?[...prev]:[]
  answers.value[caseIndex][metric.id]={value:list.includes(val)?list.filter(v=>v!==val):[...list,val],reason:'Practice'}
 }else{
  answers.value[caseIndex][metric.id]={value:val,reason:'Practice'}
 }
}
function isPicked(caseIndex:number,metric:Obj,val:any){
 const cur=answers.value[caseIndex]?.[metric.id]?.value
 return Array.isArray(cur)?cur.includes(val):String(cur??'')===String(val)
}
function submit(confirm=false){
 action(async()=>{
  const result=await api(path.value+'/calibration',{method:'POST',body:JSON.stringify({answers:answers.value,confirm})})
  feedback.value=result.cases
  if(result.confirmed)current.value=await api(path.value)
 })
}
</script>
<template>
 <details v-if="page==='config'&&!record.assignment" class="form-panel flow-details panel-card">
  <summary>{{label('前置校准与质控','Calibration & quality')}}<span v-if="record.calibration?.length"> · {{record.calibration.length}} {{label('题','cases')}}</span></summary>
  <div class="form-grid">
   <label>{{label('快评预警阈值（秒，0 为按字数自适应）','Fast-review threshold (sec, 0 = adaptive)')}}<input type="number" v-model.number="fast" min="0" max="3600"/></label>
  </div>
  <template v-if="!record.locked">
   <div class="calibration-toolbar button-row">
    <button type="button" class="secondary" :disabled="draftCases.length>=10" @click="addBlank">{{label('+ 新增校准题','+ Add calibration case')}}</button>
    <template v-if="taskList.length">
     <select v-model="pickedTask" :aria-label="label('从已导入任务添加','Add from imported tasks')" style="max-width:300px">
      <option value="">{{label('从已导入任务中选取…','Pick from imported tasks…')}}</option>
      <option v-for="t in taskList.slice(0,100)" :key="t.id" :value="t.id">{{t.sample_id}} / {{t.response_id}} · {{String(t.question||'').slice(0,28)}}</option>
     </select>
     <button type="button" class="secondary" :disabled="!pickedTask||draftCases.length>=10" @click="addFromTask">{{label('载入为校准题','Load as case')}}</button>
    </template>
    <button v-if="draftCases.length||record.calibration?.length" type="button" class="text-button danger-text" @click="save(true)">{{label('关闭并清空校准','Disable calibration')}}</button>
   </div>
   <p v-if="!draftCases.length" class="muted">{{label('可选功能：配置 3–10 道带参考评分的校准题，评审者进入盲评前需先完成练习并核对解析（校准题不计入正式统计）。','Optional: add 3–10 practice cases with reference scores. Reviewers complete calibration before formal blind review (excluded from main stats).')}}</p>
   <div v-for="(item,idx) in draftCases" :key="idx" class="calibration-card">
    <div class="section-heading"><strong>{{label('校准题','Case')}} #{{idx+1}}</strong><button type="button" class="text-button danger-text" @click="draftCases.splice(idx,1)">{{label('删除','Remove')}}</button></div>
    <div class="form-grid">
     <label>{{label('医学问题','Question')}}<textarea v-model="item.question" rows="2"/></label>
     <label>{{label('待评回答','Response')}}<textarea v-model="item.response" rows="2"/></label>
     <label class="span2">{{label('参考解析（提交后展示给评审者）','Explanation (shown after practice submission)')}}<textarea v-model="item.explanation" rows="2"/></label>
    </div>
    <div class="form-grid cal-refs">
     <label v-for="m in record.metrics" :key="m.id">
      <span>{{metricTitle(m)}} · {{label('参考分','Ref')}}</span>
      <input v-if="m.scheme.kind==='numeric'" type="number" :min="m.scheme.min" :max="m.scheme.max" :step="m.scheme.step" v-model.number="item.ratings[m.id].value"/>
      <div v-else-if="['multi','rubric'].includes(m.scheme.kind)" class="checkbox-row">
       <label v-for="o in m.scheme.options" :key="o.value"><input type="checkbox" :checked="Array.isArray(item.ratings[m.id].value)&&item.ratings[m.id].value.includes(o.value)" @change="toggleDraftMulti(item,m.id,o.value)"/>{{o.label}}</label>
      </div>
      <select v-else v-model="item.ratings[m.id].value">
       <option value="">{{label('选择参考项','Choose reference')}}</option>
       <option v-for="o in m.scheme.options" :key="o.value" :value="o.value">{{o.label}}</option>
      </select>
     </label>
    </div>
   </div>
   <p v-if="countInvalid" class="notice warning">{{label('校准题数量需为 3–10 道（当前 ','Calibration requires 3–10 cases (currently ')+draftCases.length+(lang==='en'?').':' 道）。')}}</p>
   <details class="flow-details" style="margin-top:10px">
    <summary>{{label('高级：通过 JSON 批量导入校准题','Advanced: import calibration cases via JSON')}}</summary>
    <textarea v-model="json" rows="4" :placeholder="JSON.stringify([{question:'Q',response:'A',explanation:'...',ratings:Object.fromEntries(record.metrics.map((m:any)=>[m.id,{value:'',reason:''}]))}],null,2)"/>
    <div class="button-row"><button type="button" class="secondary" :disabled="!json.trim()" @click="importJson">{{label('解析并填入上方表单','Parse into form')}}</button></div>
   </details>
  </template>
  <div class="button-row"><button class="primary" :disabled="busy||countInvalid" @click="save(false)">{{label('保存校准与质控设置','Save calibration settings')}}</button></div>
 </details>
 <section v-else-if="page==='workbench'" class="form-panel panel-card calibration-practice">
  <h2>{{label('正式盲评前 · 独立校准练习','Pre-review independent calibration')}}</h2>
  <p class="muted">{{label('请先完成以下校准题，提交后可对照参考评分与解析，确认理解量表口径后即可进入正式盲评。','Complete these practice cases first to compare against reference scores and explanations before formal review.')}}</p>
  <div v-for="(item,index) in cases" :key="index" class="panel-row calibration-card">
   <h3>{{index+1}} · {{item.question}}</h3>
   <p class="cal-response">{{item.response}}</p>
   <div class="cal-metrics">
    <div v-for="metric in visibleMetrics(record.metrics,answers[index])" :key="metric.id" class="cal-metric">
     <div class="cal-metric-head"><strong>{{metricTitle(metric)}}</strong><span v-if="feedback.length" class="badge">{{label('参考','Ref')}}: {{optionLabel(metric,feedback[index].ratings[metric.id]?.value)}}</span></div>
     <input v-if="metric.scheme.kind==='numeric'" type="number" :disabled="!!feedback.length" :min="metric.scheme.min" :max="metric.scheme.max" :step="metric.scheme.step" :value="answers[index][metric.id]?.value??''" @input="pickPractice(index,metric,Number(($event.target as HTMLInputElement).value))"/>
     <div v-else class="score-options">
      <button v-for="o in metric.scheme.options" :key="o.value" type="button" :disabled="!!feedback.length" :class="{picked:isPicked(index,metric,o.value)}" @click="pickPractice(index,metric,o.value)">{{o.label}}</button>
     </div>
    </div>
   </div>
   <p v-if="feedback.length" class="notice"><strong>{{label('参考解析：','Explanation: ')}}</strong>{{feedback[index].explanation}}</p>
  </div>
  <div class="button-row"><button :disabled="busy" class="primary" @click="submit(!!feedback.length)">{{feedback.length?label('确认复盘，解锁正式盲评','Confirm & unlock blind review'):label('提交校准练习','Submit practice')}}</button></div>
 </section>
</template>
<style scoped>
.calibration-toolbar { margin-top: 12px; flex-wrap: wrap; }
.calibration-card { margin-top: 14px; padding: 14px; border: 1px solid var(--ws-border); border-radius: 6px; background: var(--ws-raised); }
.cal-refs { margin-top: 10px; }
.calibration-practice { max-height: 82vh; overflow: auto; margin: 16px; }
.cal-response { white-space: pre-wrap; margin: 8px 0 14px; line-height: 1.75; }
.cal-metrics { display: grid; gap: 12px; }
.cal-metric-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 6px; }
</style>
