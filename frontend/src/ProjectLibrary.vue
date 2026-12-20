<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import {ref,onMounted} from 'vue'
import {Upload} from 'lucide-vue-next'
import {useProjectAction,when,type Row,type Ask} from './useProjectAction'
const props=defineProps<{ask:Ask,reviewerOnly:boolean}>()
const emit=defineEmits(['open','refresh'])
const {loading,error,status,run,request,confirm}=useProjectAction(props.ask)
const password=ref(''),trash=ref<Row[]>([])
async function reload(){trash.value=await request('/trash')}
function upload(e:Event){
 const input=e.target as HTMLInputElement
 const file=input.files?.[0];input.value=''
 if(!file)return
 run(async()=>{
  const data=new FormData();data.append('file',file)
  if(password.value)data.append('password',password.value)
  const r=await request('/restore',data)
  password.value=''
  emit('open',r.id)
 })
}
function manageTrash(p:Row,purge=false){
 run(async()=>{
  if(purge&&!await confirm('永久删除','原始文件、附件、本地快照和评审记录都将删除。外部下载的备份不受影响。','永久删除',p.name))return
  await request('/trash/'+p.id,{purge,name:p.name})
  await reload();emit('refresh')
  status.value=purge?'项目已永久删除':'项目已恢复至首页'
 })
}
onMounted(()=>run(reload))
</script>
<template>
 <div class="project-manager" :aria-busy="loading">
  <p v-if="error" role="alert" class="notice warning">{{localize(error)}}</p>
  <p v-else-if="status||loading" role="status" class="notice">{{localize(loading?'正在处理…':status)}}</p>
  <fieldset :disabled="loading">
    <section class="form-panel">
     <h2>{{localize('打开项目文件')}}</h2><p>{{localize(reviewerOnly?'轻量端支持匿名任务包（.brtask）和评审者备份，不含离线翻译。':'支持项目备份（.bioreview）和任务包（.brtask）。')}}{{localize('导入后另建项目。')}}</p>
     <label>{{localize('备份口令（未加密或任务包请留空）')}}<input type="password" v-model="password" autocomplete="off"/></label><br/><label class="file-select"><Upload :size="18"/>{{localize('选择本地文件')}}<input type="file" accept=".bioreview,.brtask" @change="upload($event)"/></label>
    </section>
    <section class="form-panel">
     <h2>{{trash.length?localize('回收站 · ')+trash.length:localize('回收站为空')}}</h2>
     <div v-for="p in trash" :key="p.id" class="manager-row"><strong>{{p.name}}</strong><span>{{when(p.deleted_at)}}</span>
      <button class="secondary" @click="manageTrash(p)">{{localize('恢复')}}</button><button class="text-button" @click="manageTrash(p,true)">{{localize('永久删除')}}</button>
     </div>
    </section>
  </fieldset>
 </div>
</template>
<style scoped src="./project-actions.css"></style>
