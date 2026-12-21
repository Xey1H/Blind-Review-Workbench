<script setup lang="ts">
import {computed,ref,watch} from 'vue'
import {useWorkspace} from './useWorkspace'
import {missing,reasonRequirement,visibleMetrics} from './reviewFlow'
type Obj=Record<string,any>
const {current,taskList,lang,ui,api,action,busy,page,notify}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const record=computed(()=>current.value!)
const path=computed(()=>'/projects/'+record.value.id)
const fast=ref(record.value.fast_seconds||0)
const draftCases=ref<Obj[]>([])
const pickedTask=ref('')
const json=ref('')
const answers=ref<Obj[]>([])
const feedback=ref<Obj[]>([])
const referencesHidden=ref(false)
let savedDraftJson=''

const isMulti=(m:Obj)=>['multi','rubric'].includes(m.scheme.kind)
const isSpecial=(value:any)=>value==='na'||value==='unknown'
const metricTitle=(m:Obj)=>lang.value==='en'?(m.name_en||ui(m.name)):m.name
const metricOptions=(m:Obj):Obj[]=>m.scheme.options||[]
function normalizeOption(m:Obj,value:any){
 return metricOptions(m).find(o=>String(o.value)===String(value))?.value??value
}
function normalizeCase(item:Obj):Obj{
 const ratings:Obj={}
 for(const m of record.value.metrics||[]){
  const saved=item.ratings?.[m.id]
  let value=saved?.value??(isMulti(m)?[]:'')
  if(!isSpecial(value)){
   if(isMulti(m))value=missing(value)?[]:(Array.isArray(value)?value:[value]).map(v=>normalizeOption(m,v))
   else if(!missing(value)&&m.scheme.kind!=='numeric')value=normalizeOption(m,value)
  }
  ratings[m.id]={value,reason:typeof saved?.reason==='string'?saved.reason:''}
 }
 return {question:item.question||'',response:item.response||'',explanation:item.explanation||'',ratings}
}
watch(()=>record.value.id,()=>{
 fast.value=record.value.fast_seconds||0
 draftCases.value=(record.value.calibration||[]).map(normalizeCase)
 savedDraftJson=JSON.stringify(draftCases.value)
 referencesHidden.value=(record.value.calibration||[]).some((item:Obj)=>!item.ratings||item.explanation===undefined)
 answers.value=(record.value.calibration||[]).map(()=>({}))
 feedback.value=[]
 pickedTask.value=''
 json.value=''
},{immediate:true})
watch(()=>JSON.stringify(record.value.metrics),()=>{
 if(page.value==='config'){
  draftCases.value=draftCases.value.map(normalizeCase)
  savedDraftJson=JSON.stringify(JSON.parse(savedDraftJson).map(normalizeCase))
 }
})

const cases=computed<Obj[]>(()=>record.value.calibration||[])
const draftCount=computed(()=>record.value.locked?cases.value.length:draftCases.value.length)
watch(()=>JSON.stringify(cases.value.map(item=>[item.question,item.response])),()=>{
 answers.value=cases.value.map(()=>({}))
 feedback.value=[]
})
function optionLabel(m:Obj,val:any){
 if(missing(val))return '—'
 const find=(v:any)=>{
  if(v==='na')return ui('不适用')
  if(v==='unknown')return ui('无法判断')
  if(m.scheme.kind==='numeric')return String(v)
  const option=metricOptions(m).find(o=>String(o.value)===String(v))
  return option?ui(option.label):'—'
 }
 return Array.isArray(val)?val.map(find).join(lang.value==='en'?', ':'、'):find(val)
}
function addBlank(){
 if(draftCases.value.length>=10)return
 draftCases.value.push(normalizeCase({question:'',response:'',explanation:''}))
}
function addFromTask(){
 const found=taskList.value.find(t=>t.id===pickedTask.value)
 if(!found||draftCases.value.length>=10)return
 const existing=found.revised_review||found.review
 draftCases.value.push(normalizeCase({question:found.question,response:found.response,explanation:existing?.notes||'',ratings:existing?.ratings||{}}))
 pickedTask.value=''
}
function selected(value:any,option:any){
 return Array.isArray(value)?value.some(v=>String(v)===String(option)):!missing(value)&&String(value)===String(option)
}
function toggleOption(value:any,option:any){
 const list=Array.isArray(value)?value:[]
 return selected(list,option)?list.filter(v=>String(v)!==String(option)):[...list,option]
}
function toggleDraftMulti(item:Obj,mid:string,val:any){
 item.ratings[mid].value=toggleOption(item.ratings[mid].value,val)
}
function importJson(){
 try{
  const parsed=JSON.parse(json.value)
  if(!Array.isArray(parsed)||parsed.some(item=>!item||typeof item!=='object'||Array.isArray(item)))throw Error()
  if(parsed.length>10){notify(label('最多允许 10 道校准题','A maximum of 10 calibration cases is allowed'));return}
  draftCases.value=parsed.map(normalizeCase)
  json.value=''
 }catch{notify(label('JSON 格式无效，请输入校准题数组','Invalid JSON array'))}
}
function exportJson(){
 json.value=JSON.stringify(draftCases.value,null,2)
}
const countInvalid=computed(()=>draftCases.value.length>0&&(draftCases.value.length<3||draftCases.value.length>10))
function save(clear=false){
 action(async()=>{
  const payload:Obj={fast_seconds:fast.value}
  if(!record.value.locked){
   const list=clear?[]:draftCases.value
   if(clear||JSON.stringify(list)!==savedDraftJson){
    payload.calibration=list.map(item=>({
     ...item,
     ratings:Object.fromEntries(visibleMetrics(record.value.metrics,item.ratings).map(m=>{
      const rating=item.ratings[m.id]
      return [m.id,{...rating,reason:reasonRequirement(m,rating.value)&&!rating.reason.trim()?item.explanation:rating.reason}]
     }))
    }))
   }
  }
  current.value=await api(path.value,{method:'PATCH',body:JSON.stringify(payload)})
  if(payload.calibration){
   // The project response hides reference ratings before calibration is completed.
   draftCases.value=payload.calibration.map(normalizeCase)
   savedDraftJson=JSON.stringify(draftCases.value)
   referencesHidden.value=false
   if(clear){pickedTask.value='';json.value=''}
  }
  answers.value=(current.value!.calibration||[]).map(()=>({}))
  feedback.value=[]
  notify(label('校准与质控配置已保存','Calibration settings saved'))
 })
}
function pickPractice(caseIndex:number,metric:Obj,val:any){
 if(feedback.value.length)return
 const answer=answers.value[caseIndex]||(answers.value[caseIndex]={})
 const prev=answer[metric.id]?.value
 const value=isMulti(metric)&&!isSpecial(val)?toggleOption(prev,val):val
 if(value===null)delete answer[metric.id]
 else answer[metric.id]={value,reason:'Practice'}
}
function isPicked(caseIndex:number,metric:Obj,val:any){
 return selected(answers.value[caseIndex]?.[metric.id]?.value,val)
}
function practiceMetrics(index:number):Obj[]{
 const metrics:Obj[]=record.value.metrics
 const visible=visibleMetrics(metrics,answers.value[index]||{})
 if(!feedback.value.length)return visible
 const reference=visibleMetrics(metrics,feedback.value[index]?.ratings||{})
 return metrics.filter((m:Obj)=>visible.includes(m)||reference.includes(m))
}
function submit(confirm=false){
 action(async()=>{
  const ratings=answers.value.map(answer=>Object.fromEntries(visibleMetrics(record.value.metrics,answer).filter(m=>answer[m.id]).map(m=>[m.id,answer[m.id]])))
  const result=await api(path.value+'/calibration',{method:'POST',body:JSON.stringify({answers:ratings,confirm})})
  feedback.value=result.cases
  answers.value=result.answers
  if(result.confirmed)current.value=await api(path.value)
 })
}
</script>
<template>
 <details v-if="page==='config'&&!record.assignment" class="form-panel flow-details panel-card">
  <summary>{{label('前置校准与质控','Calibration & quality')}}<span v-if="draftCount"> · {{draftCount}} {{label('题','cases')}}</span></summary>
  <div class="form-grid">
   <label>{{label('快评预警阈值（秒，0 为按字数自适应）','Fast-review threshold (sec, 0 = adaptive)')}}<input type="number" v-model.number="fast" min="0" max="3600" :disabled="busy"/></label>
  </div>
  <fieldset v-if="!record.locked" :disabled="busy">
   <div class="calibration-toolbar button-row">
    <button type="button" class="secondary" :disabled="draftCases.length>=10" @click="addBlank">{{label('+ 新增校准题','+ Add calibration case')}}</button>
    <select v-model="pickedTask" :aria-label="label('从已导入任务中选取','Pick from imported tasks')" :disabled="!taskList.length||draftCases.length>=10" @change="addFromTask">
     <option value="">{{taskList.length?label('从已导入任务中选取…','Pick from imported tasks…'):label('暂无可导入任务','No tasks to import')}}</option>
     <option v-for="t in taskList" :key="t.id" :value="t.id">{{t.sample_id}} / {{t.response_id}} · {{String(t.question||'').slice(0,48)}}</option>
    </select>
   </div>
   <p v-if="referencesHidden" class="notice warning">{{label('校准完成前，项目接口隐藏已保存题目的参考评分与解析。若要修改这些校准题，请重新填写参考内容或通过 JSON 导入。','The project API hides saved reference scores and explanations until calibration is confirmed. Re-enter the references or import JSON to edit these cases.')}}</p>
   <p v-if="!draftCases.length" class="muted">{{label('可选功能：配置 3–10 道带参考评分的校准题，评审者进入盲评前需先完成练习并核对解析（校准题不计入正式统计）。','Optional: add 3–10 practice cases with reference scores. Reviewers complete calibration before formal blind review (excluded from main stats).')}}</p>
   <div v-for="(item,idx) in draftCases" :key="idx" class="calibration-card">
    <div class="section-heading"><strong>{{label('校准题','Case')}} #{{idx+1}}</strong><button type="button" class="text-button danger-text" @click="draftCases.splice(idx,1)">{{label('删除','Remove')}}</button></div>
    <div class="form-grid">
     <label>{{label('医学问题','Question')}}<textarea v-model="item.question" rows="2"/></label>
     <label>{{label('待评回答','Response')}}<textarea v-model="item.response" rows="2"/></label>
     <label class="span2">{{label('参考解析（提交后展示给评审者）','Explanation (shown after practice submission)')}}<textarea v-model="item.explanation" rows="2"/></label>
    </div>
    <div class="form-grid cal-refs">
     <fieldset v-for="m in visibleMetrics(record.metrics,item.ratings)" :key="m.id" class="cal-reference">
      <legend>{{metricTitle(m)}} · {{label('参考评分','Reference score')}}<span v-if="m.required"> *</span></legend>
      <input v-if="m.scheme.kind==='numeric'" type="number" :min="m.scheme.min" :max="m.scheme.max" :step="m.scheme.step" :aria-label="metricTitle(m)+' · '+label('参考评分','Reference score')" :value="isSpecial(item.ratings[m.id].value)?'':item.ratings[m.id].value" @input="item.ratings[m.id].value=($event.target as HTMLInputElement).value===''?'':Number(($event.target as HTMLInputElement).value)"/>
      <div v-else-if="isMulti(m)" class="checkbox-row">
       <label v-for="o in metricOptions(m)" :key="o.value"><input type="checkbox" :checked="selected(item.ratings[m.id].value,o.value)" @change="toggleDraftMulti(item,m.id,o.value)"/>{{ui(o.label)}}</label>
      </div>
      <select v-else v-model="item.ratings[m.id].value" :aria-label="metricTitle(m)+' · '+label('参考评分','Reference score')">
       <option value="">{{label('选择参考项','Choose reference')}}</option>
       <option v-for="o in metricOptions(m)" :key="o.value" :value="o.value">{{ui(o.label)}}</option>
       <option v-if="m.scheme.allow_na" value="na">{{ui('不适用')}}</option>
       <option v-if="m.scheme.allow_unknown" value="unknown">{{ui('无法判断')}}</option>
      </select>
      <div v-if="m.scheme.kind==='numeric'||isMulti(m)" class="special-options">
       <button v-if="m.scheme.allow_na" type="button" :class="{picked:item.ratings[m.id].value==='na'}" :aria-pressed="item.ratings[m.id].value==='na'" @click="item.ratings[m.id].value='na'">{{ui('不适用')}}</button>
       <button v-if="m.scheme.allow_unknown" type="button" :class="{picked:item.ratings[m.id].value==='unknown'}" :aria-pressed="item.ratings[m.id].value==='unknown'" @click="item.ratings[m.id].value='unknown'">{{ui('无法判断')}}</button>
       <button v-if="!missing(item.ratings[m.id].value)" type="button" @click="item.ratings[m.id].value=isMulti(m)?[]:''">{{ui('清除')}}</button>
      </div>
      <label v-if="item.ratings[m.id].reason||reasonRequirement(m,item.ratings[m.id].value)">{{label('参考理由（留空时使用参考解析）','Reference reason (defaults to explanation)')}}<textarea v-model="item.ratings[m.id].reason" rows="2"/></label>
     </fieldset>
    </div>
   </div>
   <p v-if="countInvalid" class="notice warning">{{label('校准题数量需为 3–10 道（当前 ','Calibration requires 3–10 cases (currently ')+draftCases.length+(lang==='en'?').':' 道）。')}}</p>
   <details class="flow-details" style="margin-top:10px">
    <summary>{{label('高级：JSON 批量导入/导出','Advanced: bulk JSON import/export')}}</summary>
    <textarea v-model="json" rows="6" :aria-label="label('校准题 JSON','Calibration cases JSON')" :placeholder="label('粘贴校准题 JSON 数组，或导出当前表单。','Paste a calibration case JSON array, or export the current form.')"/>
    <div class="button-row">
     <button type="button" class="secondary" :disabled="!json.trim()" @click="importJson">{{label('导入并填入表单','Import into form')}}</button>
     <button type="button" class="secondary" @click="exportJson">{{label('导出 JSON 到文本框','Export JSON to text box')}}</button>
    </div>
   </details>
  </fieldset>
  <div class="button-row">
   <button v-if="!record.locked" type="button" class="secondary danger-text" :disabled="busy||(!draftCases.length&&!record.calibration?.length)" @click="save(true)">{{label('清空关闭校准','Clear & disable calibration')}}</button>
   <button type="button" class="primary" :disabled="busy||(!record.locked&&countInvalid)" @click="save(false)">{{label('保存校准与质控设置','Save calibration settings')}}</button>
  </div>
 </details>
 <section v-else-if="page==='workbench'" class="form-panel panel-card calibration-practice">
  <h2>{{label('正式盲评前 · 独立校准练习','Pre-review independent calibration')}}</h2>
  <p class="muted">{{label('请先完成以下校准题，提交后可对照参考评分与解析，确认理解量表口径后即可进入正式盲评。','Complete these practice cases first to compare against reference scores and explanations before formal review.')}}</p>
  <div v-for="(item,index) in cases" :key="index" class="panel-row calibration-card">
   <h3>{{index+1}} · {{item.question}}</h3>
   <p class="cal-response">{{item.response}}</p>
   <div class="cal-metrics">
    <div v-for="metric in practiceMetrics(index)" :key="metric.id" class="cal-metric">
     <div class="cal-metric-head"><strong>{{metricTitle(metric)}}</strong><span v-if="feedback.length" class="badge">{{label('参考','Ref')}} · {{optionLabel(metric,feedback[index]?.ratings?.[metric.id]?.value)}}</span></div>
     <fieldset class="metric-wizard" :disabled="busy||!!feedback.length" :aria-label="metricTitle(metric)">
      <input v-if="metric.scheme.kind==='numeric'" class="metric-number-input" type="number" :min="metric.scheme.min" :max="metric.scheme.max" :step="metric.scheme.step" :aria-label="metricTitle(metric)" :value="isSpecial(answers[index]?.[metric.id]?.value)?'':answers[index]?.[metric.id]?.value??''" @input="pickPractice(index,metric,($event.target as HTMLInputElement).value===''?null:Number(($event.target as HTMLInputElement).value))"/>
      <div v-else :class="['score-options',{'level-options':metric.scheme.kind==='level','binary-options':metric.scheme.kind!=='level'&&metricOptions(metric).length===2}]">
       <button v-for="o in metricOptions(metric)" :key="o.value" type="button" :class="{picked:isPicked(index,metric,o.value)}" :aria-pressed="isPicked(index,metric,o.value)" :title="ui(o.description||o.label)" @click="pickPractice(index,metric,o.value)"><span>{{ui(o.label)}}</span><small v-if="metric.scheme.kind==='rubric'">{{o.weight}}{{ui(' 分')}}</small></button>
      </div>
      <div class="special-options">
       <button v-if="metric.scheme.allow_na" type="button" :class="{picked:isPicked(index,metric,'na')}" :aria-pressed="isPicked(index,metric,'na')" @click="pickPractice(index,metric,'na')">{{ui('不适用')}}</button>
       <button v-if="metric.scheme.allow_unknown" type="button" :class="{picked:isPicked(index,metric,'unknown')}" :aria-pressed="isPicked(index,metric,'unknown')" @click="pickPractice(index,metric,'unknown')">{{ui('无法判断')}}</button>
       <button v-if="!missing(answers[index]?.[metric.id]?.value)&&!feedback.length" type="button" @click="delete answers[index][metric.id]">{{ui('清除')}}</button>
      </div>
     </fieldset>
    </div>
   </div>
   <p v-if="feedback.length" class="notice"><strong>{{label('参考解析：','Explanation: ')}}</strong>{{feedback[index].explanation}}</p>
  </div>
  <div class="button-row"><button type="button" :disabled="busy" class="primary" @click="submit(!!feedback.length)">{{feedback.length?label('确认复盘，解锁正式盲评','Confirm & unlock blind review'):label('提交校准练习','Submit practice')}}</button></div>
 </section>
</template>
<style scoped>
.calibration-toolbar { margin-top: 12px; flex-wrap: wrap; }
.calibration-toolbar select { max-width: 100%; min-width: 0; }
.calibration-card { margin-top: 14px; padding: 14px; border: 1px solid var(--ws-border); border-radius: 6px; background: var(--ws-raised); }
.cal-refs { margin-top: 10px; }
.cal-reference { min-width: 0; }
.cal-reference legend { margin-bottom: 6px; color: var(--ws-label); font-weight: 500; }
.cal-reference .checkbox-row { display: flex; flex-wrap: wrap; gap: 8px 14px; margin: 4px 0; }
.cal-reference .checkbox-row label { display: inline-flex; align-items: center; gap: 6px; }
.cal-reference .checkbox-row input[type="checkbox"] { width: 14px; }
.cal-reference .special-options:empty, .cal-metric .special-options:empty { display: none; }
.cal-reference .special-options, .cal-metric .special-options { flex-wrap: wrap; }
.cal-reference .special-options button, .cal-metric .special-options button { font-size: 12px; }
.calibration-practice { max-height: 82vh; overflow: auto; margin: 16px; }
.cal-response { white-space: pre-wrap; margin: 8px 0 14px; line-height: 1.75; }
.cal-metrics { display: grid; gap: 12px; }
.cal-metric .metric-wizard { padding: 0; }
.cal-metric-head { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 6px; }
</style>
