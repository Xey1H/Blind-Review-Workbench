<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import {computed,ref,watch,onBeforeUnmount} from 'vue'
type Row=Record<string,any>
const props=defineProps<{pid:string,generateMode:boolean,preview:Row,field?:string,api:(path:string,init?:RequestInit)=>Promise<any>}>()
const emit=defineEmits(['clean','generated','running'])
const path='/projects/'+props.pid
const identity=ref(true),working=ref(false),error=ref('')
let disposed=false
onBeforeUnmount(()=>{disposed=true;emit('running',false)})
function running(v:boolean){working.value=v;emit('running',v)}
async function clean(){
 running(true);error.value=''
 try{
  const d=await props.api(path+'/redact',{method:'POST',body:JSON.stringify({token:props.preview.token,identity:identity.value})})
  if(!disposed)emit('clean',d)
 }catch(e:any){error.value=e.message}finally{running(false)}
}
</script>
<template>
 <details v-if="preview.privacy?.total" open>
  <summary>{{localize('检测到 ')}}{{preview.privacy.total}}{{localize(' 处隐私或模型线索')}}</summary>
  <ul><li v-for="hit in preview.privacy.hits">{{localize('第 ')}}{{hit.row}}{{localize(' 行 · ')}}{{hit.field}}　<mark>{{localize(hit.kind)}} {{hit.excerpt}}</mark></li></ul>
  <div class="button-row"><label><input type="checkbox" v-model="identity"/> {{localize('一并遮盖正文中的模型名')}}</label>
   <button class="secondary" :disabled="working" @click="clean">{{localize('脱敏并重新预览')}}</button>
  </div>
  <p>{{localize('最多显示 100 处。直接导入保留原件，脱敏后仅保存处理过的表格。')}}</p>
 </details>
 <p class="muted"><span v-if="preview.identity_fields.length">{{localize('模型列（')}}{{preview.identity_fields.join(localize('、'))}}{{localize('）默认隐藏。 ')}}</span>{{localize('请核对正文和附件中的身份信息。')}}</p>
 <p v-if="error" role="alert" class="notice warning">{{localize(error)}}</p>
</template>
<style scoped>
details{padding:14px 0;line-height:1.7}summary{cursor:pointer;font-weight:600}
ul{max-height:150px;overflow:auto}mark{background:#ffe0ab;color:#422700;border-radius:4px;padding:2px 5px}
.button-row{margin-top:10px}p{font-size:14px}

.hp-feature-mode:not(.workspace-dark) details { color: var(--ws-detail); }
.hp-feature-mode:not(.workspace-dark) mark { background: #fef3c7; color: #78350f; border-bottom: 1px solid #d97706; }
</style>
