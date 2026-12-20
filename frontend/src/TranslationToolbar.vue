<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import {ref,computed,watch,onBeforeUnmount} from 'vue'
import {Languages,LoaderCircle,RefreshCw} from 'lucide-vue-next'
type Obj=Record<string,any>
const props=defineProps<{projectId:string,taskId:string,scope:'source'|'answer',text:string,glossary?:Record<string,string>,record?:Obj,mode:string}>()
const emit=defineEmits(['mode','translated'])
const loading=ref(false),error=ref('')
let controller:AbortController|undefined
const hasEnglish=computed(()=>{const words=props.text.match(/[a-z]{2,}/gi)||[];const chinese=(props.text.match(/[\u4e00-\u9fff]/g)||[]).length;return /[a-z]{2,}[ ,]+[a-z]{2,}[ ,]+[a-z]{2,}/i.test(props.text)||(words.length>=3&&words.join('').length>chinese)})
function setMode(mode:string){localStorage.setItem('bioreview-translation-'+props.scope,mode);emit('mode',mode)}
const terms=computed(()=>Object.entries(props.glossary||{}).filter(([k])=>props.text.toLowerCase().includes(k.toLowerCase())))
const visible=computed(()=>hasEnglish.value||!!props.record)
const record=computed(()=>props.record?.engine==='local'?props.record:undefined)
async function translate(){
 if(loading.value)return
 const request=new AbortController();controller=request;const id=props.taskId;loading.value=true;error.value=''
 try{const r=await fetch(`/api/projects/${props.projectId}/tasks/${id}/translate`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({scope:props.scope,refresh:!!record.value}),signal:request.signal});const result=await r.json();if(!r.ok)throw new Error(typeof result.detail==='string'?result.detail:'本地翻译失败，请重试');if(props.taskId!==id||controller!==request)return;emit('translated',result);setMode('bilingual')}
 catch(e:any){if(e.name!=='AbortError'&&props.taskId===id&&controller===request)error.value=e.message}
 finally{if(controller===request)loading.value=false}
}
watch(()=>props.taskId,()=>{controller?.abort();controller=undefined;loading.value=false;error.value='';emit('mode',record.value?localStorage.getItem('bioreview-translation-'+props.scope)||'original':'original')})
onBeforeUnmount(()=>controller?.abort())
</script>
<template>
 <div v-if="visible" class="translation-toolbar" :aria-busy="loading">
  <div class="translation-actions"><template v-if="record"><div class="translation-view-tabs" :aria-label="localize(scope==='source'?'材料译读模式':'回答译读模式')"><button v-for="v in [{id:'original',label:'原文'},{id:'bilingual',label:'对照'},{id:'chinese',label:'中文'}]" :key="v.id" :aria-pressed="mode===v.id" @click="setMode(v.id)">{{localize(v.label)}}</button></div><span class="translation-machine-label" :title="localize('请核对原文中的术语、剂量和否定词 · ')+record.model+' · '+record.at">{{localize('离线译文（仅供参考）')}}</span><button class="translation-refresh" :disabled="loading"  :aria-label="localize('重新翻译当前栏')" @click="translate"><LoaderCircle v-if="loading" class="spin" :size="13"/><RefreshCw v-else :size="13"/></button></template><button v-else class="translation-trigger" :disabled="loading" @click="translate"><LoaderCircle v-if="loading" class="spin" :size="14"/><Languages v-else :size="15"/>{{localize(loading?'正在本地翻译…':'译为中文')}}</button><span v-if="loading" class="translation-machine-label" role="status">{{localize(record?'正在本地重新翻译…':'首次加载模型可能稍慢')}}</span></div>
  <details style="font-size:14px;max-height:120px;overflow:auto" v-if="terms.length"><summary>{{localize('术语对照 · ')}}{{terms.length}}</summary><div v-for="[name,meaning] in terms">{{name}}　{{meaning}}</div></details>
  <p v-if="error" class="translation-error" role="alert">{{localize(error)}}<button @click="translate">{{localize('重试')}}</button></p>
 </div>
</template>
