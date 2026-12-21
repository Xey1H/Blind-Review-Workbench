<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import {computed,ref,onMounted} from 'vue'
import {Download,RotateCcw} from 'lucide-vue-next'
import {useProjectAction,when,type Row,type Ask} from './useProjectAction'
const props=defineProps<{project:Row,tasks:Row[],ask:Ask,api:(path:string,init?:RequestInit)=>Promise<any>}>()
const emit=defineEmits(['open','updated'])
const base='/projects/'+props.project.id
const {loading,error,status,run,request,confirm}=useProjectAction(props.ask)
const snapshots=ref<Row[]>([]),mode=ref('template'),count=ref(Math.min(10,props.tasks.length))
const password=ref(''),repeatPassword=ref(''),encrypted=ref(true)
const form=ref({name:props.project.name,description:props.project.description||'',reviewer_id:props.project.reviewer_id})
const changed=computed(()=>Object.entries(form.value).some(([k,v])=>v!==(props.project[k]||'')))
function saveInfo(){
 run(async()=>{
  const fields={name:form.value.name.trim(),description:form.value.description.trim(),reviewer_id:form.value.reviewer_id.trim()}
  const updated=await props.api(base,{method:'PATCH',body:JSON.stringify(fields)})
  form.value=fields
  emit('updated',updated)
  status.value='项目资料已保存'
 })
}
async function reload(){snapshots.value=await request(base+'/snapshots')}
function backup(){
 run(async()=>{
  if(!encrypted.value&&!await confirm('导出未加密文件','文件包含原始材料、身份映射和评分，请确认保存位置。','继续下载'))return
  await request(base+'/backup',encrypted.value?{password:password.value}:undefined,'BioReview-'+props.project!.id.slice(0,8)+'.bioreview')
  password.value='';repeatPassword.value=''
 })
}
function unlock(){
 run(async()=>{
  if(!await confirm('解锁材料与量表','解锁后可补充导入新模型或调整量表。系统会先自动保存一份本机快照；仅适用于尚未分发任务包和未揭盲的本地项目。','确认解锁'))return
  const updated=await props.api(base+'/unlock',{method:'POST'})
  emit('updated',updated)
  status.value='已解锁，可继续补充导入或修改量表'
  await reload()
 })
}
onMounted(()=>run(reload))
</script>
<template>
 <div class="project-manager" :aria-busy="loading">
  <p v-if="error" role="alert" class="notice warning">{{localize(error)}}</p>
  <p v-else-if="status||loading" role="status" class="notice">{{localize(loading?'正在处理…':status)}}</p>
  <fieldset :disabled="loading">
    <section class="form-panel" v-if="!project.assignment">
     <h2>{{localize('基本信息')}}</h2>
     <form @submit.prevent="saveInfo">
      <div class="form-grid">
       <label>{{localize('项目名称')}}<input required maxlength="200" v-model="form.name"/></label>
       <label>{{localize('评审者编号')}}<input required maxlength="80" v-model="form.reviewer_id"/></label>
      </div>
      <label>{{localize('项目说明')}}<textarea v-model="form.description" rows="2"/></label>
      <div class="manager-actions"><button class="primary" :disabled="!changed||!form.name.trim()||!form.reviewer_id.trim()">{{localize('保存基本信息')}}</button><span v-if="form.reviewer_id.trim()!==project.reviewer_id" class="muted">{{localize('历史评价保留原编号')}}</span></div>
     </form>
    </section>
    <section v-else class="form-panel"><h2>{{project.name}}</h2><p>{{localize('任务包已指定评审者 ')}}{{project.reviewer_id}}</p></section>
    <details v-if="project.locked&&!project.revealed_at&&!project.assignment&&!project.allocation&&!project.issued" class="flow-details">
     <summary>{{localize('解锁材料与量表（补充导入或修正配置）')}}</summary>
     <p class="muted">{{localize('仅在尚未分发多人任务包且未揭盲前可用。解锁前系统会自动保存本机快照，已填写的评分记录会保留。')}}</p>
     <div class="manager-actions"><button class="secondary" @click="unlock">{{localize('解锁项目结构')}}</button></div>
    </details>
    <details v-if="!project.assignment" class="flow-details"><summary>{{localize('复制项目')}}</summary>
     <p>{{localize('保留量表和书签，不复制评分、附件和协作记录。')}}</p>
     <div class="manager-actions"><select v-model="mode" :aria-label="localize('复制范围')"><option value="template">{{localize('仅配置')}}</option><option value="materials">{{localize('配置与全部任务')}}</option><option value="pilot">{{localize('抽样预评审')}}</option></select>
      <input v-if="mode==='pilot'" v-model.number="count" type="number" min="1" :max="tasks.length" :aria-label="localize('抽样数量')"/>
      <button class="primary" @click="run(async()=>emit('open',(await request(base+'/copy',{mode,count})).id))">{{localize('创建副本')}}</button>
     </div>
    </details>
    <details class="flow-details">
     <summary>{{localize('项目备份')}}</summary><p v-if="encrypted">{{localize('请妥善保管口令，丢失后无法恢复备份。')}}</p>
     <label class="compact-check"><input type="checkbox" v-model="encrypted"/>{{localize('使用口令加密备份')}}</label>
     <div v-if="encrypted" class="manager-actions"><input v-model="password" type="password" :placeholder="localize('备份口令，至少 10 个字符')" autocomplete="new-password"/><input v-model="repeatPassword" type="password" :placeholder="localize('再次输入口令')" autocomplete="new-password"/><span v-if="repeatPassword&&password!==repeatPassword">{{localize('两次口令不一致')}}</span></div>
     <button class="primary" :disabled="encrypted&&(password.length<10||password!==repeatPassword)" @click="backup"><Download :size="16"/>{{localize(encrypted?'下载加密备份':'下载未加密备份')}}</button>
    </details>
    <details class="flow-details">
     <summary>{{localize('本机快照 · ')}}{{snapshots.length}}</summary><div class="manager-actions"><button class="secondary" @click="run(async()=>{snapshots=await request(base+'/snapshots',{});status='已保存本机快照'})">{{localize('保存快照')}}</button></div>
     <details class="info"><summary>{{localize('ⓘ 快照规则')}}</summary><p>{{localize('每完成 20 条、完成全部任务时，以及首次分发、合并、撤销导入和揭盲前自动保存。保留最近 5 份，恢复时会建立独立副本。本机快照和工作数据库未加密。')}}</p></details>
     <div v-for="s in snapshots" :key="s.id" class="manager-row"><strong>{{when(s.time*1000)}}</strong><span>{{(s.size/1024).toFixed(1)}} KB</span>
      <button class="secondary" @click="run(async()=>emit('open',(await request(base+'/snapshots/'+s.id,{})).id))"><RotateCcw :size="15"/>{{localize('恢复为副本')}}</button>
     </div>
    </details>
  </fieldset>
 </div>
</template>
<style scoped src="./project-actions.css"></style>
