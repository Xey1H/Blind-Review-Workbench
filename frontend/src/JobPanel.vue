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
 <section class="form-panel" v-if="job.id||importMode==='generate'&&preview">
  <div v-if="job.id" class="button-row"><strong>{{job.done}} / {{job.total}}</strong> · {{label('失败','Failed')}} {{job.failed}} · {{job.input}} / {{job.output}} tokens · ≈ {{job.cost.toFixed(4)}}
   <button v-if="job.status==='running'" @click="control('pause')">{{label('暂停','Pause')}}</button><button v-else-if="job.status==='paused'" @click="control('resume')">{{label('继续','Resume')}}</button><button v-else-if="job.failed" @click="control('retry')">{{label('重试失败项','Retry failed')}}</button><button v-else @click="control('preview')">{{label('转入匿名预览','Preview for review')}}</button>
  </div>
  <template v-if="preview&&importMode==='generate'&&(!job.id||job.status==='finished')">
   <label v-for="item in services"><input v-model="chosen" type="checkbox" :value="item.id"/>{{item.name}} · {{item.model}} · {{item.base_url}}</label>
   <details><summary>{{label('提示词和费用','Prompts & cost')}}</summary><label>System<textarea v-model="config.system"/></label><label>{{label('模板','Template')}}<textarea v-model="config.template"/></label><label>{{label('并发','Concurrency')}}<input type="number" v-model.number="config.limit" min="1" max="8"/></label><label>{{label('每百万 Token 单价','Price per million tokens')}}<input type="number" v-model.number="config.price" min="0"/></label></details>
   <label><input type="checkbox" v-model="consent"/>{{label('已脱敏并授权向所选地址发送问题与病史，可能收费','I authorize sending de-identified questions and context to selected endpoints. Charges may apply.')}}</label>
   <button :disabled="!consent||!chosen.length||!mapping.question" @click="start">{{label('开始生成','Start generation')}}</button>
  </template>
 </section>
</template>
