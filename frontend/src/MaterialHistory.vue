<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import {computed,ref,watch} from 'vue'
import {useProjectAction,type Row,type Ask} from './useProjectAction'
const props=defineProps<{project:Row,tasks:Row[],ask:Ask}>()
const emit=defineEmits(['refresh','locate'])
const base='/projects/'+props.project.id
const {loading,error,status,run,request,confirm}=useProjectAction(props.ask)
const search=ref(''),page=ref(0),specialty=ref('')
watch(()=>props.tasks,()=>{page.value=0;specialty.value=''})
const last=computed(()=>props.project?.imports?.at(-1))
const rows=computed(()=>props.tasks.filter(t=>(!specialty.value||t.specialty===specialty.value)&&
 [t.sample_id,t.response_id,t.question,t.response,t.response_b].join(' ').toLowerCase().includes(search.value.trim().toLowerCase())))
const specialties=computed(()=>[...new Set(props.tasks.map(t=>t.specialty).filter(Boolean))])
function undo(){
 run(async()=>{
  if(!await confirm('撤销最后一批导入',localize('将移除本批 {count} 条任务，撤销前自动保存快照。',{count:last.value.count}),'撤销导入'))return
  await request(base+'/undo-import',{token:last.value.token})
  page.value=0;emit('refresh');status.value='已撤销最后一批'
 })
}
</script>
<template>
 <div class="project-manager" :aria-busy="loading">
  <p v-if="error" role="alert" class="notice warning">{{localize(error)}}</p>
  <p v-else-if="status||loading" role="status" class="notice">{{localize(loading?'正在处理…':status)}}</p>
  <fieldset :disabled="loading">
    <section class="form-panel">
     <div class="section-heading"><h2>{{localize('已导入 ')}}{{tasks.length}}{{localize(' 条任务')}}</h2><button v-if="!project.locked&&last" class="secondary" @click="undo">{{localize('撤销最后一批导入')}}</button></div>
     <details v-if="last" class="info"><summary>{{localize('已导入 ')}}{{project.imports.length}}{{localize(' 批 · 最近 ')}}{{last.count}}{{localize(' 条')}}</summary>
       <div v-for="(batch,i) in project.imports" :key="batch.token">{{localize('第 ')}}{{Number(i)+1}}{{localize(' 批 · ')}}{{batch.count}}{{localize(' 条 ')}}{{batch.randomized?localize(' · 已随机化'):''}} {{batch.balance_ab?localize(' · A/B 平衡'):''}}</div>
     </details>
     <details class="info">
      <summary>{{localize('查找已导入任务')}}</summary>
      <div class="manager-actions"><input :aria-label="localize('搜索已导入任务')" v-model="search" type="search" :placeholder="localize('搜索编号、问题或回答')" @input="page=0"/><select v-if="specialties.length" v-model="specialty" :aria-label="localize('专科')" @change="page=0"><option value="">{{localize('全部专科')}}</option><option v-for="s in specialties">{{s}}</option></select></div>
     <p v-if="search.trim()||specialty" role="status">{{localize('匹配 ')}}{{rows.length}}{{localize(' 条任务')}}</p>
     <div v-for="r in rows.slice(page*25,page*25+25)" :key="r.id" class="manager-row"><strong>{{r.sample_id}} / {{r.response_id}}</strong><span>{{r.question}}</span><button class="text-button" @click="emit('locate',r.id)">{{localize('在工作台打开')}}</button></div>
     <div v-if="rows.length>25" class="manager-actions"><button class="secondary" :disabled="!page" @click="page--">{{localize('上一页')}}</button>{{page+1}} / {{Math.ceil(rows.length/25)}}<button class="secondary" :disabled="(page+1)*25>=rows.length" @click="page++">{{localize('下一页')}}</button></div>
     </details>
    </section>
  </fieldset>
 </div>
</template>
<style scoped src="./project-actions.css"></style>
