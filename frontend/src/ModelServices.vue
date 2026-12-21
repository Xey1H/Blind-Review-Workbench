<script setup lang="ts">
import {ref,onMounted} from 'vue'
import {useWorkspace} from './useWorkspace'
const {lang,api,action,busy}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const presets:Record<string,{base_url:string,model:string}>={
 DeepSeek:{base_url:'https://api.deepseek.com',model:'deepseek-chat'},
 '通义千问':{base_url:'https://dashscope.aliyuncs.com/compatible-mode/v1',model:'qwen-plus'},
 OpenAI:{base_url:'https://api.openai.com/v1',model:'gpt-4o-mini'},
 Ollama:{base_url:'http://127.0.0.1:11434/v1',model:'qwen2.5'},
 'OpenAI-compatible':{base_url:'http://127.0.0.1:8000/v1',model:'gpt-4o-mini'}
}
type Profile={id:string,name:string,model:string,provider:string,base_url:string,temperature:number,timeout:number,roles:string[]}
const blank=()=>({name:'',provider:'Ollama',...presets.Ollama,temperature:0.1,timeout:60,roles:[] as string[],api_key:''})
const profiles=ref<Profile[]>([]),draft=ref(blank()),editing=ref(''),deleting=ref(''),tested=ref('')
const roles=[['generate','批量生成','Generation'],['evidence','证据核查','Evidence'],['independent','独立评价','Independent review']]
const providerLabel=(provider:string)=>provider==='通义千问'?label('通义千问','Qwen'):provider
async function load(){profiles.value=(await api('/services')).filter((profile:Profile)=>profile.id!=='api')}
onMounted(()=>action(load))
function providerChanged(){
 const preset=presets[draft.value.provider]
 if(preset)Object.assign(draft.value,preset)
 draft.value.api_key=''
}
function reset(){editing.value='';draft.value=blank()}
function edit(profile:Profile){
 editing.value=profile.id
 draft.value={name:profile.name,model:profile.model,provider:profile.provider,base_url:profile.base_url,temperature:profile.temperature,timeout:profile.timeout,roles:[...profile.roles],api_key:''}
 deleting.value=''
}
function save(){action(async()=>{
 await api(editing.value?'/services/'+editing.value:'/services',{method:editing.value?'PUT':'POST',body:JSON.stringify(draft.value)})
 tested.value='';reset();await load()
})}
function test(profile:Profile){action(async()=>{
 tested.value=''
 await api('/services/'+profile.id+'/test',{method:'POST'})
 tested.value=profile.id
})}
function remove(profile:Profile){action(async()=>{
 await api('/services/'+profile.id,{method:'DELETE'})
 if(editing.value===profile.id)reset()
 deleting.value='';await load()
})}
</script>
<template>
 <section class="form-panel narrow panel-card">
  <h2>{{label('模型服务','Model services')}}</h2>
  <p>{{label('在此登记批量生成、证据核查和独立评价所用的模型服务。','Register the model services used for batch generation, evidence checks and independent review.')}}</p>
  <p v-if="!profiles.length" class="muted">{{label('尚未登记模型服务。','No model services registered yet.')}}</p>
  <div class="manager-row" v-for="profile in profiles" :key="profile.id">
   <span><strong>{{profile.name}} · {{profile.model}}</strong><small>{{providerLabel(profile.provider)}} · {{profile.base_url}}</small><small v-if="profile.roles.length">{{roles.filter(([key])=>profile.roles.includes(key)).map(([,zh,en])=>label(zh,en)).join(' · ')}}</small><small v-if="tested===profile.id" role="status">{{label('连接成功','Connected')}}</small></span>
   <button class="secondary" :disabled="busy" @click="test(profile)">{{label('测试','Test')}}</button>
   <button class="secondary" :disabled="busy" :aria-pressed="editing===profile.id" @click="edit(profile)">{{label('编辑','Edit')}}</button>
   <button class="secondary" :disabled="busy" @click="deleting=profile.id">{{label('删除','Delete')}}</button>
   <div v-if="deleting===profile.id" class="delete-confirmation" role="group">
    <span>{{label('删除此服务及其已保存的 API Key？','Delete this service and its saved API key?')}}</span>
    <button class="primary" :disabled="busy" @click="remove(profile)">{{label('确认删除','Confirm deletion')}}</button>
    <button class="secondary" :disabled="busy" @click="deleting=''">{{label('取消','Cancel')}}</button>
   </div>
  </div>
  <form class="service-form" @submit.prevent="save">
   <h3>{{editing?label('编辑服务','Edit service'):label('新增服务','Add service')}}</h3>
   <fieldset :disabled="busy">
    <div class="form-grid">
     <label>{{label('服务名称','Service name')}}<input v-model.trim="draft.name" required/></label>
     <label>{{label('服务商','Provider')}}<select v-model="draft.provider" @change="providerChanged"><option v-if="!Object.hasOwn(presets,draft.provider)" :value="draft.provider">{{draft.provider}}</option><option v-for="provider in Object.keys(presets)" :key="provider" :value="provider">{{providerLabel(provider)}}</option></select></label>
     <label class="span2">Base URL<input v-model="draft.base_url" type="url" required/></label>
     <label>{{label('模型名称','Model name')}}<input v-model.trim="draft.model" required/></label>
     <label>API Key<input v-model="draft.api_key" type="password" autocomplete="new-password" :placeholder="editing?label('留空沿用已保存的密钥','Leave blank to keep saved key'):''"/></label>
     <label>{{label('温度','Temperature')}}<input v-model.number="draft.temperature" type="number" min="0" max="2" step="any" required/></label>
     <label>{{label('超时（秒）','Timeout (s)')}}<input v-model.number="draft.timeout" type="number" min="1" max="300" step="any" required/></label>
    </div>
    <div class="checkbox-row"><label v-for="[key,zh,en] in roles" :key="key"><input type="checkbox" v-model="draft.roles" :value="key"/>{{label(zh,en)}}</label></div>
   </fieldset>
   <div class="button-row"><button type="submit" class="primary" :disabled="busy">{{editing?label('保存修改','Save changes'):label('新增服务','Add service')}}</button><button v-if="editing" type="button" class="secondary" :disabled="busy" @click="reset">{{label('取消','Cancel')}}</button></div>
  </form>
 </section>
</template>
<style scoped>
.manager-row { gap: 10px; padding: 12px 0; }
.manager-row span { min-width: 0; overflow-wrap: anywhere; }
.manager-row strong { display: block; color: var(--ws-text); font-size: 13px; }
.manager-row small { display: block; margin-top: 3px; color: var(--ws-muted); font-size: 12px; }
.manager-row, .service-form { border-top: 1px solid var(--ws-border); }
.service-form { padding-top: 16px; }
.delete-confirmation { display: flex; flex: 1 1 100%; align-items: center; flex-wrap: wrap; gap: 8px; }
</style>
