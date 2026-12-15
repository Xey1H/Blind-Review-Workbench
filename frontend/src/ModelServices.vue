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
 <details class="form-panel narrow"><summary>{{label('模型服务','Model services')}}</summary>
 <div class="button-row" v-for="profile in profiles">{{profile.name}} · {{profile.model}} · {{profile.base_url}}<button @click="action(async()=>{await api('/services/'+profile.id+'/test',{method:'POST'});notify(label('连接成功','Connected'))})">{{label('测试','Test')}}</button></div>
 <form @submit.prevent="save"><label>{{label('服务名称','Service name')}}<input v-model="draft.name" required/></label><select v-model="draft.provider"><option>Ollama</option><option>OpenAI-compatible</option></select><label>Base URL<input v-model="draft.base_url" type="url" required/></label><label>{{label('模型','Model')}}<input v-model="draft.model" required/></label><label>API Key<input v-model="draft.api_key" type="password" autocomplete="off"/></label><label>Temperature<input v-model.number="draft.temperature" type="number" min="0" max="2" step="0.1"/></label><label v-for="[key,zh,en] in roles"><input type="checkbox" v-model="draft.roles" :value="key"/>{{label(zh,en)}}</label><button class="primary">{{label('新增服务','Add service')}}</button></form>
 </details>
</template>
