<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount,watch} from 'vue'
import {useWorkspace} from './useWorkspace'
const {lang,api,action,selectedId,preview,mapping,generated,importMode}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const job=ref<any>({}),services=ref<any[]>([]),chosen=ref<string[]>([]),consent=ref(false)
const config=ref({limit:2,price:0,system:'',template:'{{context}}\n{{question}}'})
const path='/projects/'+selectedId.value+'/jobs'
let timer:number|undefined
async function refresh(){job.value=await api(path)}
onMounted(async()=>{timer=window.setInterval(()=>{if(job.value.status==='running')void refresh()},1800);await refresh()})
onBeforeUnmount(()=>clearInterval(timer))
watch(importMode,async mode=>{if(mode==='generate'){services.value=await api('/services');chosen.value=services.value.filter(item=>item.roles.includes('generate')).map(item=>item.id)}},{immediate:true})
watch([chosen,config,preview],()=>consent.value=false,{deep:true})
function start(){action(async()=>{
 const destinations=Object.fromEntries(services.value.map(item=>[item.id,item.base_url]))
 await api(path,{method:'POST',body:JSON.stringify({...config.value,services:chosen.value,destinations,token:preview.value!.token,mapping:mapping.value,consent:consent.value})});await refresh()
})}
function control(operation:string){action(async()=>{
 const result=await api(`${path}/${job.value.id}/${operation}`,{method:'POST'})
 if(operation==='preview')await generated(new File([JSON.stringify(result.rows)],'generated.json'),result.models)
 await refresh()
})}
</script>
<template>
 <section class="form-panel panel-card" v-if="job.id||importMode==='generate'&&preview">
  <div v-if="job.id" class="manager-actions job-status"><span><strong>{{job.done}} / {{job.total}}</strong> · {{label('失败','Failed')}} {{job.failed}} · {{job.input}} / {{job.output}} tokens · ≈ {{job.cost.toFixed(4)}}</span>
   <button v-if="job.status==='running'" class="secondary" @click="control('pause')">{{label('暂停','Pause')}}</button><button v-else-if="job.status==='paused'" class="primary" @click="control('resume')">{{label('继续','Resume')}}</button><button v-else-if="job.failed" class="secondary" @click="control('retry')">{{label('重试失败项','Retry failed')}}</button><button v-else class="primary" @click="control('preview')">{{label('转入匿名预览','Preview for review')}}</button>
  </div>
  <template v-if="preview&&importMode==='generate'&&(!job.id||job.status==='finished')">
   <div v-if="services.length" class="check-stack job-services"><label v-for="item in services" :key="item.id"><input v-model="chosen" type="checkbox" :value="item.id"/><span><strong>{{item.name}} · {{item.model}}</strong><small>{{item.base_url}}</small></span></label></div>
   <label>{{label('模板','Template')}}<textarea v-model="config.template" rows="3"/></label>
   <details class="flow-details">
    <summary>{{label('提示词和费用','Prompts & cost')}}</summary>
    <div class="form-grid"><label class="span2">System<input v-model="config.system"/></label><label>{{label('并发','Concurrency')}}<input type="number" v-model.number="config.limit" min="1" max="8"/></label><label>{{label('每百万 Token 单价','Price per million tokens')}}<input type="number" v-model.number="config.price" min="0"/></label></div>
   </details>
   <label class="compact-check job-consent"><input type="checkbox" v-model="consent"/>{{label('已脱敏并授权向所选地址发送问题与病史，可能收费','I authorize sending de-identified questions and context to selected endpoints. Charges may apply.')}}</label>
   <div class="button-row"><button class="primary" :disabled="!consent||!chosen.length||!mapping.question" @click="start">{{label('开始生成','Start generation')}}</button></div>
  </template>
 </section>
</template>
<style scoped>
.job-status { padding: 10px 12px; border: 1px solid var(--ws-border); border-radius: 6px; background: var(--ws-raised); font-variant-numeric: tabular-nums; }
.job-status span { flex: 1 1 180px; min-width: 0; overflow-wrap: anywhere; }
.job-services { display: grid; gap: 8px; margin-bottom: 14px; }
.job-services label { padding: 10px 12px; border: 1px solid var(--ws-border); border-radius: 5px; background: var(--ws-raised); cursor: pointer; }
.job-services label:has(:checked) { background: var(--tint); border-color: var(--accent); }
.job-services span { min-width: 0; overflow-wrap: anywhere; }
.job-services small { display: block; color: var(--ws-muted); font-size: 12px; }
.job-consent { align-items: flex-start; padding: 10px 12px; border: 1px solid var(--ws-warning-border); background: var(--ws-warning-bg); color: var(--ws-warning-text); border-radius: 5px; }
.job-consent input { margin-top: 4px; }
</style>
