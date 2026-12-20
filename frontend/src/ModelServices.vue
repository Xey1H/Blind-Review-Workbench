<script setup lang="ts">
import {ref,onMounted} from 'vue'
import {useWorkspace} from './useWorkspace'
const {lang,api,action,notify}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const profiles=ref<any[]>([]),draft=ref({name:'',model:'',provider:'Ollama',base_url:'http://127.0.0.1:11434/v1',temperature:0.1,timeout:60,roles:[],api_key:''})
const roles=[['generate','批量生成','Generation'],['evidence','证据核查','Evidence'],['independent','独立评价','Independent review']]
async function load(){profiles.value=await api('/services')}
onMounted(load)
function save(){action(async()=>{await api('/services',{method:'POST',body:JSON.stringify(draft.value)});draft.value.api_key='';await load()})}
</script>
<template>
 <details class="form-panel narrow flow-details panel-card"><summary>{{label('模型服务','Model services')}}</summary>
  <div class="manager-row" v-for="profile in profiles" :key="profile.id"><span><strong>{{profile.name}} · {{profile.model}}</strong><small>{{profile.base_url}}</small></span><button class="secondary" @click="action(async()=>{await api('/services/'+profile.id+'/test',{method:'POST'});notify(label('连接成功','Connected'))})">{{label('测试','Test')}}</button></div>
  <form @submit.prevent="save">
   <div class="form-grid">
    <label>{{label('服务名称','Service name')}}<input v-model="draft.name" required/></label>
    <label>{{label('服务商','Provider')}}<select v-model="draft.provider"><option>Ollama</option><option>OpenAI-compatible</option></select></label>
    <label class="span2">Base URL<input v-model="draft.base_url" type="url" required/></label>
    <label>{{label('模型','Model')}}<input v-model="draft.model" required/></label>
    <label>API Key<input v-model="draft.api_key" type="password" autocomplete="off"/></label>
    <label>Temperature<input v-model.number="draft.temperature" type="number" min="0" max="2" step="0.1"/></label>
   </div>
   <div class="checkbox-row"><label v-for="[key,zh,en] in roles" :key="key"><input type="checkbox" v-model="draft.roles" :value="key"/>{{label(zh,en)}}</label></div>
   <div class="button-row"><button type="submit" class="primary">{{label('新增服务','Add service')}}</button></div>
  </form>
 </details>
</template>
<style scoped>
.manager-row { gap: 10px; padding: 12px 0; }
.manager-row span { min-width: 0; overflow-wrap: anywhere; }
.manager-row strong { display: block; color: var(--ws-text); font-size: 13px; }
.manager-row small { display: block; margin-top: 3px; color: var(--ws-muted); font-size: 12px; }
.manager-row+form { border-top: 1px solid var(--ws-border); padding-top: 16px; }
</style>
