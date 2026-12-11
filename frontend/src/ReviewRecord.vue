<script setup lang="ts">
type Obj=Record<string,any>
const props=defineProps<{data:Obj,metrics:Obj[],human?:Obj}>()
const labels:Obj={summary:'摘要',evidence:'证据',unknown_reason:'无法判断原因',metrics:'建议指标',reason:'理由',value:'评分',definition:'定义',name:'名称',translations:'译文'}
function display(value:any):string{if(value==null||value==='')return '—';if(Array.isArray(value))return value.map(display).join('\n');if(typeof value==='object')return Object.entries(value).map(([k,v])=>(labels[k]||k)+'：'+display(v)).join('\n');return String(value)}
function score(m:Obj,r:Obj|undefined){const v=r?.value;return m.scheme.options.find((o:Obj)=>String(o.value)===String(v))?.label??display(v)}
</script>
<template>
 <div class="review-record">
  <table v-if="data.ratings" class="checklist-table"><thead><tr><th>指标</th><th v-if="human">医生评分</th><th>本轮评分</th><th>理由与证据</th></tr></thead><tbody><tr v-for="m in metrics" :key="m.id"><th>{{m.name}}</th><td v-if="human">{{score(m,human[m.id])}}</td><td>{{score(m,data.ratings[m.id])}}<strong v-if="human&&JSON.stringify(human[m.id]?.value)!==JSON.stringify(data.ratings[m.id]?.value)"> · 分歧</strong></td><td>{{data.ratings[m.id]?.reason||'—'}}<p v-if="data.ratings[m.id]?.evidence">证据：{{display(data.ratings[m.id].evidence)}}</p><p v-if="data.ratings[m.id]?.unknown_reason">无法判断：{{display(data.ratings[m.id].unknown_reason)}}</p></td></tr></tbody></table>
  <template v-for="(v,k) in data" :key="k"><section v-if="k!=='ratings'&&v!=null&&v!==''"><h4>{{labels[k]||k}}</h4><p style="white-space:pre-wrap;overflow-wrap:anywhere">{{display(v)}}</p></section></template>
  <details><summary>查看原始数据结构</summary><pre>{{JSON.stringify(data,null,2)}}</pre></details>
 </div>
</template>
