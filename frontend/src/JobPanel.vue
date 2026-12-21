<script setup lang="ts">
import {ref,computed,onMounted,onBeforeUnmount,watch} from 'vue'
import {useWorkspace} from './useWorkspace'
const {lang,api,action,selectedId,preview,mapping,generated,importMode,importName,busy,error,go}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const job=ref<any>({}),services=ref<any[]>([]),chosen=ref<string[]>([]),consent=ref(false)
const servicesLoaded=ref(false),jobLoaded=ref(false)
const registered=computed(()=>services.value.filter(item=>item.id!=='api'))
const available=computed(()=>services.value.filter(item=>item.id!=='api'||item.has_key||item.provider==='Ollama'))
const config=ref({limit:2,price:0,system:'',template:'{{context}}\n{{question}}'})
const path='/projects/'+selectedId.value+'/jobs'
let timer:number|undefined
let refreshVersion=0
async function refresh(){
 const version=++refreshVersion
 const result=await api(path)
 if(version===refreshVersion){job.value=result;jobLoaded.value=true}
}
onMounted(async()=>{
 timer=window.setInterval(()=>{if(!busy.value&&(!jobLoaded.value||job.value.status==='running'))void refresh().catch(()=>{})},1800)
 try{await refresh()}catch(e:any){error.value=e.message}
})
onBeforeUnmount(()=>clearInterval(timer))
watch(importMode,async mode=>{
 if(mode!=='generate')return
 servicesLoaded.value=false
 await action(async()=>{
  services.value=await api('/services')
  chosen.value=registered.value.filter(item=>item.roles.includes('generate')).map(item=>item.id)
  if(!registered.value.length&&available.value.some(item=>item.id==='api'))chosen.value=['api']
  servicesLoaded.value=true
 })
},{immediate:true})
watch([chosen,config,preview,mapping],()=>consent.value=false,{deep:true})
function redact(){action(async()=>{
 const token=preview.value!.token
 const result=await api('/projects/'+selectedId.value+'/redact',{method:'POST',body:JSON.stringify({token,identity:true})})
 if(preview.value?.token===token){preview.value=result;importName.value='redacted.json'}
})}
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
 <section class="form-panel panel-card" v-if="job.id||importMode==='generate'">
  <h2>{{label('批量生成','Batch generation')}}</h2>
  <div v-if="job.id" class="manager-actions job-status"><span><strong>{{job.done}} / {{job.total}}</strong> · {{label('失败','Failed')}} {{job.failed}} · {{job.input}} / {{job.output}} tokens · ≈ {{job.cost.toFixed(4)}}</span>
   <button v-if="job.status==='running'" class="secondary" :disabled="busy" @click="control('pause')">{{label('暂停','Pause')}}</button><button v-else-if="job.status==='paused'" class="primary" :disabled="busy" @click="control('resume')">{{label('继续','Resume')}}</button><button v-else-if="job.failed" class="secondary" :disabled="busy" @click="control('retry')">{{label('重试失败项','Retry failed')}}</button><button v-else class="primary" :disabled="busy" @click="control('preview')">{{label('转入匿名预览','Preview for review')}}</button>
  </div>
  <p v-if="job.status==='running'||job.status==='paused'" class="muted">{{label('生成进度已保存在本地，返回此页可继续查看与操作。','Generation progress is saved locally. Return here to view and manage the job.')}}</p>
  <template v-if="importMode==='generate'&&(!job.id||job.status==='finished')">
   <div v-if="servicesLoaded&&!registered.length" class="notice">
    <div>
     <p v-if="!available.length">{{label('尚未登记模型服务，请先前往『API 与软件设置』新增模型服务（支持 DeepSeek、通义千问、OpenAI 或本机 Ollama）。','No model services are registered. Go to API & settings to add a model service (DeepSeek, Qwen, OpenAI or local Ollama).')}}</p>
     <p v-else>{{label('可直接使用已保存的默认模型 API，也可前往设置添加更多模型。','You can use the saved default model API or add more models in settings.')}}</p>
     <button class="secondary" :disabled="busy" @click="go('settings')">{{label('API 与软件设置','API & settings')}}</button>
    </div>
   </div>
   <p v-if="!preview" class="muted">{{label('上传题库并选择问题列后，即可配置批量生成任务。','Upload a question bank and select the question column to configure a batch job.')}}</p>
   <template v-if="preview&&servicesLoaded&&available.length">
    <div class="check-stack job-services"><label v-for="item in available" :key="item.id"><input v-model="chosen" type="checkbox" :value="item.id" :disabled="busy"/><span><strong>{{item.id==='api'?label('默认模型 API','Default model API'):item.name}} · {{item.model}}</strong><small>{{item.base_url}}</small></span></label></div>
    <div v-if="preview.privacy?.total" class="notice warning"><div><strong>{{label('检测到隐私或模型线索','Privacy or model identifiers detected')}} · {{preview.privacy.total}}</strong><p>{{label('发送前请核对材料，并先处理隐私线索。','Review the material and redact identifiers before sending.')}}</p><button class="secondary" :disabled="busy" @click="redact">{{label('脱敏并重新预览','Redact and preview again')}}</button></div></div>
    <label>{{label('模板','Template')}}<textarea v-model="config.template" rows="3"/></label>
    <details class="flow-details">
     <summary>{{label('提示词和费用','Prompts & cost')}}</summary>
     <div class="form-grid"><label class="span2">{{label('系统提示词','System prompt')}}<input v-model="config.system"/></label><label>{{label('并发','Concurrency')}}<input type="number" v-model.number="config.limit" min="1" max="8"/></label><label>{{label('每百万 Token 单价','Price per million tokens')}}<input type="number" v-model.number="config.price" min="0"/></label></div>
    </details>
    <label class="compact-check job-consent"><input type="checkbox" v-model="consent"/>{{label('已脱敏并授权向所选地址发送问题与病史，可能收费','I authorize sending de-identified questions and context to selected endpoints. Charges may apply.')}}</label>
    <div class="button-row"><button class="primary" :disabled="busy||!jobLoaded||!consent||!chosen.length||!mapping.question" @click="start">{{label('开始生成','Start generation')}}</button></div>
   </template>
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
