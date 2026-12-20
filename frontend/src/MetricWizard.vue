<script setup lang="ts">
import {computed,ref,watch,nextTick,onMounted,onBeforeUnmount} from 'vue'
import {ChevronLeft,ChevronRight,Check,CheckCircle2,CornerDownLeft,CircleAlert} from 'lucide-vue-next'
import {ratingProblem,reasonRequirement} from './reviewFlow'
import {translateLabel} from './i18n'

type Obj=Record<string,any>
const props=defineProps<{items?:Obj[],metrics:Obj[],modelValue:Obj,taskKey:string,disabled:boolean,busy:boolean,language:string}>()
const emit=defineEmits(['update:modelValue','complete'])
const index=ref(0),stage=ref<'score'|'reason'>('score'),message=ref('')
const panel=ref<HTMLElement|null>(null),reasonInput=ref<HTMLTextAreaElement|null>(null),numberInput=ref<HTMLInputElement|null>(null)
const metric=computed(()=>props.metrics[index.value]),summary=computed(()=>index.value>=props.metrics.length)
const rating=computed(()=>metric.value?props.modelValue[metric.value.id]||{value:null,reason:''}:{value:null,reason:''})
const en=computed(()=>props.language==='en')
const localize=(label:string,values?:Record<string,string|number>)=>translateLabel(props.language,label,values)
const metricName=(m:Obj)=>en.value?m.name_en||localize(m.name):m.name
const multiple=computed(()=>['multi','rubric'].includes(metric.value?.scheme.kind))
const missing=(value:any)=>value===undefined||value===null||value===''||(Array.isArray(value)&&!value.length)
function validation(m:Obj,includeReason=true):string{return ratingProblem(m,props.modelValue[m.id],includeReason)}
const reasonHint=computed(()=>metric.value?localize(reasonRequirement(metric.value,rating.value.value)):'')
const focusedOption=ref<Obj|null>(null)
const anchorHint=computed(()=>{
 const m=metric.value;if(!m||m.scheme.kind!=='level')return ''
 const selected=focusedOption.value||m.scheme.options.find((o:Obj)=>String(o.value)===String(rating.value.value))
 if(selected)return selected.description&&selected.description!==selected.label?localize(selected.description):''
 const ends=[m.scheme.options[0],m.scheme.options.at(-1)].filter(Boolean)
 return ends.filter((o:Obj)=>o.description&&o.description!==o.label).map((o:Obj)=>localize(o.label)+' · '+localize(o.description)).join(' / ')
})
function validateAll(){const i=props.metrics.findIndex(m=>validation(m));if(i<0)return true;move(i);message.value=validation(props.metrics[i]);return false}
defineExpose({validateAll})
const filled=computed(()=>props.metrics.filter(m=>!missing(props.modelValue[m.id]?.value)).length)
const completed=computed(()=>props.metrics.filter(m=>!validation(m)).length)
const remaining=computed(()=>props.metrics.length-completed.value)
function summaryIssue(m:Obj){
 if(!validation(m))return ''
 if(missing(props.modelValue[m.id]?.value))return localize('缺少评分')
 return localize(validation(m,false)?'评分无效':'需填写理由')
}
function displayScore(m:Obj){const value=props.modelValue[m.id]?.value;const label=(v:any)=>v==='na'?(en.value?'Not applicable':'不适用'):v==='unknown'?(en.value?'Cannot judge':'无法判断'):localize(m.scheme.options.find((o:Obj)=>String(o.value)===String(v))?.label??String(v));return missing(value)?(en.value?'Not rated':'未评'):Array.isArray(value)?value.map(label).join(en.value?', ':'、'):label(value)}
function checkItem(index:number){
 const selected=new Set<number>(rating.value.selected||[])
 if(index<0)selected.clear();else if(selected.has(index))selected.delete(index);else selected.add(index)
 const weights=(props.items||[]).map(item=>Number(item.weight))
 const raw=weights.reduce((sum,weight,key)=>sum+(selected.has(key)?weight:0),0)
 const max=weights.reduce((sum,weight)=>sum+Math.max(0,weight),0),min=weights.reduce((sum,weight)=>sum+Math.min(0,weight),0)
 const ratio=max?raw/max:min?1-raw/min:0
 update({selected:[...selected],raw,value:Number((100*Math.min(1,Math.max(0,ratio))).toFixed(2))})
}
function update(patch:Obj){if(props.disabled||props.busy||!metric.value)return;message.value='';emit('update:modelValue',{...props.modelValue,[metric.value.id]:{...rating.value,...patch}})}
function pick(value:any){if(multiple.value){const values=Array.isArray(rating.value.value)?[...rating.value.value]:[];update({value:values.includes(value)?values.filter(v=>v!==value):[...values,value]})}else update({value});stage.value='score'}
function revealReason(){reasonInput.value?.focus({preventScroll:true});reasonInput.value?.scrollIntoView({block:'nearest',behavior:'auto'})}
function focusScore(){void nextTick(()=>{const scroll=panel.value?.closest('.pane-scroll');if(scroll instanceof HTMLElement)scroll.scrollTop=0;if(metric.value?.scheme.kind==='numeric')numberInput.value?.focus({preventScroll:true});else panel.value?.focus({preventScroll:true})})}
function focusReason(){if(props.disabled||props.busy)return;const problem=validation(metric.value,false);if(problem){message.value=problem;focusScore();return}stage.value='reason';message.value='';void nextTick(revealReason)}
function move(i:number,validate=false){
 if(props.busy)return
 if(validate&&!props.disabled){const problem=validation(metric.value);if(problem){message.value=problem;stage.value='reason';void nextTick(revealReason);return}}
 index.value=Math.max(0,Math.min(i,props.metrics.length));stage.value='score';message.value='';focusedOption.value=null
 localStorage.setItem('bioreview-metric-'+props.taskKey,String(index.value))
 if(summary.value)emit('complete');else focusScore()
}
function advance(){if(!summary.value)move(index.value+1,true)}
function keydown(e:KeyboardEvent){
 if(e.defaultPrevented||e.isComposing||e.keyCode===229||e.ctrlKey||e.metaKey||e.altKey||props.disabled||props.busy||summary.value)return
 const target=e.target as HTMLElement
 if(target.closest('.modal-backdrop,.hp-editor'))return
 const inside=!!panel.value?.contains(target)
 if(!inside&&target.closest('input,textarea,select,button,a,[contenteditable]'))return
 if(target.matches('textarea')&&target!==reasonInput.value)return
 if(inside&&target.closest('button')&&!target.closest('.score-options'))return
 if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();if(e.repeat)return;if(target===reasonInput.value||stage.value==='reason')advance();else focusReason();return}
 if(target.matches('input,textarea,select,[contenteditable]')||e.shiftKey)return
 if(metric.value.case_specific)return
 if(metric.value.scheme.kind==='numeric'){
  if(/^\d$/.test(e.key)){e.preventDefault();update({value:Number(e.key)});void nextTick(()=>{numberInput.value?.focus()})}return
 }
 if(/^[0-9]$/.test(e.key)){
  const i=e.key==='0'?9:Number(e.key)-1,o=metric.value.scheme.options[i]
  if(o){e.preventDefault();pick(o.value)}
 }else if(e.key.toLowerCase()==='n'&&metric.value.scheme.allow_na){e.preventDefault();update({value:'na'})}
 else if(e.key.toLowerCase()==='u'&&metric.value.scheme.allow_unknown){e.preventDefault();update({value:'unknown'})}
}
watch(()=>props.taskKey,()=>{const saved=localStorage.getItem('bioreview-metric-'+props.taskKey);const first=props.metrics.findIndex(m=>validation(m));index.value=saved===null?Math.max(0,first):Math.max(0,Math.min(Number(saved)||0,props.metrics.length));stage.value='score';message.value=''}, {immediate:true})
watch(()=>props.metrics,()=>{index.value=Math.min(index.value,props.metrics.length)})
onMounted(()=>window.addEventListener('keydown',keydown))
onBeforeUnmount(()=>window.removeEventListener('keydown',keydown))
</script>

<template>
 <div ref="panel" class="metric-wizard" tabindex="-1" :aria-label="localize('逐项评价')">
  <div v-if="metrics.length>1&&!summary" class="metric-step-track" role="group" :aria-label="en?'Metrics':'切换指标'"><button v-for="(m,i) in metrics" :key="m.id" type="button" :disabled="busy" :title="metricName(m)" :aria-label="localize('查看指标 ')+metricName(m)+(!validation(m)?localize('，已填写'):'')" :aria-current="i===index?'step':undefined" :class="{active:i===index,done:!validation(m)}" @click="move(i)">{{i+1}}<Check v-if="!validation(m)" :size="11" aria-hidden="true"/></button><small class="metric-count">{{en?'Rated':'已填'}} {{filled}} / {{metrics.length}}</small></div>
  <template v-if="metric&&!summary">
   <div class="metric-step-title"><h3>{{metricName(metric)}}<span v-if="metric.required" class="required"> *</span></h3><small>{{metric.scheme.kind==='numeric'?`${metric.scheme.min}–${metric.scheme.max}`:metric.scheme.kind==='level'?localize('{count} 级评分',{count:metric.scheme.options.length}):localize(multiple?'多选判断':'单选判断')}}</small></div>
   <p class="metric-definition">{{localize(metric.definition)}}</p>
   <fieldset :disabled="disabled||busy" :aria-label="metricName(metric)">
    <div v-if="metric.case_specific"><label v-for="(item,key) in items" :key="key"><input type="checkbox" :checked="rating.selected?.includes(key)" :disabled="disabled||busy" @change="checkItem(key)"/> {{item.item}} ({{item.weight}})</label><button @click="checkItem(-1)">{{en?'None apply':'均未命中'}}</button> {{rating.raw??'—'}} · {{rating.value??'—'}}%</div>
    <input v-else-if="metric.scheme.kind==='numeric'" ref="numberInput" class="metric-number-input" type="number" :min="metric.scheme.min" :max="metric.scheme.max" :step="metric.scheme.step" :value="['na','unknown'].includes(rating.value)?'':rating.value" :aria-label="localize('{metric}评分',{metric:metricName(metric)})" @input="update({value:($event.target as HTMLInputElement).value===''?null:Number(($event.target as HTMLInputElement).value)});stage='score'" @focus="stage='score'"/>
    <div v-else :class="['score-options',{'level-options':metric.scheme.kind==='level','binary-options':metric.scheme.kind!=='level'&&metric.scheme.options.length===2}]"><button v-for="(o,i) in metric.scheme.options" :key="o.value" type="button" :class="{picked:Array.isArray(rating.value)?rating.value.includes(o.value):rating.value===o.value}" :aria-pressed="Array.isArray(rating.value)?rating.value.includes(o.value):rating.value===o.value" :title="localize(o.description||o.label)" @focus="focusedOption=o" @mouseenter="focusedOption=o" @mouseleave="focusedOption=null" @blur="focusedOption=null" @click="pick(o.value)"><kbd v-if="Number(i)<10&&metric.scheme.kind!=='level'">{{Number(i)===9?0:Number(i)+1}}</kbd><span>{{localize(o.label)}}</span><small v-if="metric.scheme.kind==='rubric'">{{o.weight}}{{localize(' 分')}}</small></button></div>
    <div v-if="metric.scheme.kind==='rubric'" class="muted">{{localize('加权合计：')}}{{metric.scheme.options.filter((o:Obj)=>Array.isArray(rating.value)&&rating.value.includes(o.value)).reduce((n:number,o:Obj)=>n+Number(o.weight||0),0)}}</div>
    <p v-if="anchorHint" class="metric-anchor" role="status">{{anchorHint}}</p><div class="special-options"><button v-if="metric.scheme.allow_na" :class="{picked:rating.value==='na'}" @click="update({value:'na'});stage='score'">N · {{en?'Not applicable':'不适用'}}</button><button v-if="metric.scheme.allow_unknown" :class="{picked:rating.value==='unknown'}" @click="update({value:'unknown'});stage='score'">U · {{en?'Cannot judge':'无法判断'}}</button><button v-if="!missing(rating.value)" @click="update({value:null});stage='score'">{{en?'Clear':'清除'}}</button></div>
    <label class="metric-reason-label"><span class="metric-stage-label" :class="{active:stage==='reason'}">{{en?'Reason':'评价理由'}}<strong v-if="reasonHint" class="required" :title="reasonHint">{{en?'Required':'必填'}}</strong></span><textarea :aria-required="!!reasonHint" ref="reasonInput" class="metric-reason" :value="rating.reason||''" :aria-label="localize('{metric}评价理由',{metric:metricName(metric)})" rows="5"  :placeholder="en?(reasonHint?'Explain your rating':'Optional'):reasonHint||'选填'" :title="en?'Shift + Enter for a new line':'Shift + Enter 换行'" @focus="stage='reason'" @input="update({reason:($event.target as HTMLTextAreaElement).value})"></textarea></label>
   </fieldset>
   <p v-if="message" class="metric-step-error" role="alert">{{localize(message)}}</p>
   <div class="metric-step-navigation"><button v-if="index>0" class="secondary" :disabled="busy" @click="move(index-1)"><ChevronLeft :size="14"/>{{en?'Previous':'上一指标'}}</button><button class="primary" :disabled="busy" @click="advance">{{index===metrics.length-1?(en?'Review ratings':'核对评分'):(en?'Next metric':'下一指标')}}<CornerDownLeft :size="14"/></button></div>
  </template>
  <div v-else class="metric-wizard-summary" :class="{'summary-incomplete':remaining}">
   <CircleAlert v-if="remaining" :size="26"/><CheckCircle2 v-else :size="26"/>
   <h3>{{remaining?localize('还有 {count} 项待补充',{count:remaining}):en?'Metrics ready for review':'评分汇总'}}</h3>

   <button v-for="(m,i) in metrics" :key="m.id" class="metric-summary-row" @click="move(i)">
    <span class="metric-summary-copy"><span>{{metricName(m)}}</span><small v-if="modelValue[m.id]?.reason">{{modelValue[m.id].reason}}</small></span>
    <span class="metric-summary-value"><strong>{{displayScore(m)}}</strong><small v-if="summaryIssue(m)" class="metric-summary-issue">{{summaryIssue(m)}}</small></span>
    <ChevronRight :size="14"/>
   </button>
  </div>
 </div>
</template>
