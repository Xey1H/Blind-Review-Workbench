<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
type Obj=Record<string,any>
defineProps<{data:Obj,metrics:Obj[],human?:Obj,comparison?:'AI'}>()
const labels:Obj={summary:'摘要',evidence:'证据',unknown_reason:'无法判断原因',metrics:'建议指标',reason:'理由',value:'评分',definition:'定义',name:'名称',translations:'译文'}
function display(value:any):string{if(value==null||value==='')return '—';if(Array.isArray(value))return value.map(display).join('\n');if(typeof value==='object')return Object.entries(value).map(([k,v])=>localize(labels[k]||k)+localize('：')+display(v)).join('\n');return String(value)}
function score(m:Obj,r:Obj|undefined){
 const label=(value:any)=>{
  if(value==='na')return localize('不适用')
  if(value==='unknown')return localize('无法判断')
  return localize(m.scheme.options?.find((o:Obj)=>String(o.value)===String(value))?.label??display(value))
 }
 const value=r?.value
 return Array.isArray(value)?value.map(label).join(localize('、'))||'—':label(value)
}
function differs(a:any,b:any){
 const normalized=(value:any)=>Array.isArray(value)?value.map(String).sort():value==null?'':String(value)
 return JSON.stringify(normalized(a))!==JSON.stringify(normalized(b))
}
</script>
<template>
 <div class="review-record">
  <ul v-if="data.ratings" class="record-metrics">
   <li v-for="m in metrics" :key="m.id" class="record-metric">
    <div class="record-metric-heading"><strong>{{localize(m.name)}}</strong><span v-if="human&&differs(human[m.id]?.value,data.ratings[m.id]?.value)" class="record-difference">{{localize(comparison==='AI'?'分歧':'有变化')}}</span></div>
    <div class="record-scores"><span v-if="human">{{localize(comparison==='AI'?'医生':'上一轮')}} <b>{{score(m,human[m.id])}}</b></span><span>{{localize(comparison==='AI'?'AI':'本轮')}} <b>{{score(m,data.ratings[m.id])}}</b></span></div>
    <p v-if="data.ratings[m.id]?.reason">{{display(data.ratings[m.id].reason)}}</p>
    <p v-if="data.ratings[m.id]?.evidence"><strong>{{localize('证据')}}</strong> {{display(data.ratings[m.id].evidence)}}</p>
    <p v-if="data.ratings[m.id]?.unknown_reason"><strong>{{localize('无法判断原因')}}</strong> {{display(data.ratings[m.id].unknown_reason)}}</p>
   </li>
  </ul>
  <template v-for="(v,k) in data" :key="k"><section v-if="k!=='ratings'&&v!=null&&v!==''"><h4>{{localize(labels[k]||k)}}</h4><p style="white-space:pre-wrap;overflow-wrap:anywhere">{{display(v)}}</p></section></template>
  <details><summary>{{localize('查看原始数据结构')}}</summary><pre>{{JSON.stringify(data,null,2)}}</pre></details>
 </div>
</template>
