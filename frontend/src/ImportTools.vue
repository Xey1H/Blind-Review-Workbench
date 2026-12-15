<script setup lang="ts">
import {computed,ref,watch,onBeforeUnmount} from 'vue'
type Row=Record<string,any>
const props=defineProps<{pid:string,generateMode:boolean,preview:Row,field?:string,api:(path:string,init?:RequestInit)=>Promise<any>}>()
const emit=defineEmits(['clean','generated','running'])
const path='/projects/'+props.pid
const identity=ref(true),working=ref(false),error=ref(''),names=ref(''),destination=ref(''),agree=ref(false)
const models=computed(()=>Array.from(new Set(names.value.trim().split(/[,，\s]+/).filter(Boolean))))
const total=computed(()=>props.preview.count*models.value.length)
const done=ref(0)
let stop=false,disposed=false,rows:Row[]=[]
onBeforeUnmount(()=>{disposed=true;stop=true;emit('running',false)})
watch([names,()=>props.field],()=>{stop=true;rows=[];done.value=0;agree.value=false})
function running(v:boolean){working.value=v;emit('running',v)}
async function clean(){
 running(true);error.value=''
 try{
  const d=await props.api(path+'/redact',{method:'POST',body:JSON.stringify({token:props.preview.token,identity:identity.value})})
  if(!disposed)emit('clean',d)
 }catch(e:any){error.value=e.message}finally{running(false)}
}
watch(()=>props.generateMode,v=>{agree.value=false;if(v&&!destination.value)void configure()},{immediate:true})
async function configure(){
 try{const d=await props.api('/settings');destination.value=d.base_url;names.value=d.model}
 catch(e:any){error.value=e.message}
}
async function generate(){
 if(models.value.some(x=>/^(?:sample_id|question|__proto__|constructor|prototype)$/i.test(x))){error.value='请检查模型名称，不能与问题字段重名。';return}
 running(true);stop=false;error.value=''
 try{
  while(!stop&&done.value<total.value){
   const index=Math.floor(done.value/models.value.length), model=models.value[done.value%models.value.length]
   const body={token:props.preview.token,index,model,field:props.field,destination:destination.value,consent:agree.value}
   const d=await props.api(path+'/generate',{method:'POST',body:JSON.stringify(body)})
   if(disposed||body.field!==props.field)return
   rows[index]??={sample_id:'Q'+props.preview.token.slice(0,6)+'-'+(index+1),...d.case,question:d.question}
   rows[index][model]=d.answer
   done.value++
  }
  if(done.value===total.value&&!disposed)emit('generated',new File([JSON.stringify(rows)],'generated.json',{type:'application/json'}),models.value)
 }catch(e:any){error.value='第 '+(Math.floor(done.value/models.value.length)+1)+' 行 · '+e.message}
 finally{running(false)}
}
</script>
<template>
 <details v-if="preview.privacy?.total" open>
  <summary>检测到 {{preview.privacy.total}} 处隐私或模型线索</summary>
  <ul><li v-for="hit in preview.privacy.hits">第 {{hit.row}} 行 · {{hit.field}}　<mark>{{hit.kind}} {{hit.excerpt}}</mark></li></ul>
  <div class="button-row"><label><input type="checkbox" v-model="identity"/> 一并遮盖正文中的模型名</label>
   <button class="secondary" :disabled="working" @click="clean">脱敏并重新预览</button>
  </div>
  <p>最多显示 100 处。直接导入保留原件，脱敏后仅保存处理过的表格。</p>
 </details>
 <p class="muted"><span v-if="preview.identity_fields.length">模型列（{{preview.identity_fields.join('、')}}）默认隐藏。 </span>请核对正文和附件中的身份信息。</p>
 <div v-if="generateMode">
  <p>仅发送「{{field||'请选择医学问题列'}}」至 {{destination}}。共 {{total}} 次请求，可能产生费用。</p>
  <label>模型名称，每行一个<textarea rows="3" v-model="names" :disabled="working"/></label>
  <p>共 {{preview.count}} 道题 × {{models.length}} 个模型。新表仅保留问题和回答，离开页面会丢失进度。</p>
  <label><input type="checkbox" v-model="agree" :disabled="working"/> 我已核对授权和脱敏情况，同意发送上述问题</label>
  <div class="button-row">
   <button v-if="working" class="secondary" @click="stop=true">当前请求结束后暂停</button>
   <button v-else :disabled="!agree||!field||!total||!destination" class="primary" @click="generate">{{done?'继续':'开始'}}生成</button>
   <span role="status">{{done}} / {{total}} 次请求</span>
  </div>
 </div>
 <p v-if="error" role="alert" class="notice warning">{{error}}</p>
</template>
<style scoped>
details{padding:14px 0;line-height:1.7}summary{cursor:pointer;font-weight:600}
ul{max-height:150px;overflow:auto}mark{background:#ffe0ab;color:#422700;border-radius:4px;padding:2px 5px}
.button-row{margin-top:10px}p{font-size:14px}
</style>
