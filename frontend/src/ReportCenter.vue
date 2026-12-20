<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {computed,ref,onMounted} from 'vue'
import {Download} from 'lucide-vue-next'
import {useProjectAction,when,type Row,type Ask} from './useProjectAction'
import {useWorkspace} from './useWorkspace'
const {lang}=useWorkspace()
import ModelReport from './ModelReport.vue'
const props=defineProps<{project:Row,tasks:Row[],ask:Ask,initial:Row,pending:number}>()
const emit=defineEmits(['refresh','navigate'])
const base='/projects/'+props.project.id
const {loading,error,status,run,request,confirm}=useProjectAction(props.ask)
const team=ref<Row>({issued:[],reviewers:[],metrics:[],differences:[]})
const value=(n:number|null)=>n==null?'—':n.toFixed(3)
const mapping=ref<Row[]>([])
const basis=ref(props.initial.basis||'latest'),drafts=ref(!!props.initial.drafts),raw=ref(false)
const tabs=computed(()=>[
 ...props.project.assignment?[]:[['blind','揭盲与模型对比']],
 ...!props.project.assignment&&props.project.revealed_at&&props.tasks.some(task=>task.ai_records?.some((record:Row)=>record.operation==='independent'))?[['judge',lang.value==='en'?'Judge validation':'人机裁判校准']]:[],
 ['checklist','过程清单'],['records','原始记录'],
 ...props.project.assignment?[]:[['team','多人一致性']]
])
const tab=ref(tabs.value.find(t=>t[0]===props.initial.tab)?.[0]||tabs.value[0][0])
const formats=[
 ['xlsx','完整评审工作簿','人工评分、复核、量表、标注和 AI 记录','completed_review.xlsx'],
 ['csv','评分长表','按任务、回答和指标逐行整理','raw_ratings.csv'],
 ['jsonl','完整记录','逐条保留各轮评价与标注','review_results.jsonl'],
 ['zip','科研结果包','导出记录、量表、审计日志与 HTML 报告','BioReview_Completed.zip']
]
async function reload(){
 if(props.project.assignment)return
 team.value=await request(base+'/team')
 if(props.project.revealed_at)mapping.value=await request(base+'/mapping')
}
function exportFile(fmt:string,filename:string){
 const query=new URLSearchParams({basis:basis.value,include_raw:String(fmt==='zip'&&raw.value&&!!props.project.revealed_at)})
 run(()=>request(base+'/export/'+fmt+'?'+query,undefined,filename))
}
function checklist(){
 const query=new URLSearchParams({basis:basis.value,include_drafts:String(drafts.value)})
 run(()=>request(base+'/checklist.xlsx?'+query,undefined,'review_checklist.xlsx'))
}
function reveal(){
 run(async()=>{
  if(!await confirm('冻结评价并揭盲','揭盲后本项目无法再评分、复核或合并。系统会先保存本地快照。请输入完整项目名称。','确认揭盲',props.project?.name))return
  await request(base+'/reveal',{name:props.project?.name})
  mapping.value=await request(base+'/mapping')
  emit('refresh');await reload()
 })
}
onMounted(()=>run(reload))
</script>
<template>
 <div class="project-manager" :aria-busy="loading">
  <p v-if="error" role="alert" class="notice warning">{{localize(error)}}</p>
  <p v-else-if="status||loading" role="status" class="notice">{{localize(loading?'正在处理…':status)}}</p>
  <fieldset :disabled="loading">
  <nav :aria-label="localize('报告分类')">
   <button v-for="[id,label] in tabs" :key="id" :aria-pressed="tab===id" @click="tab=id;status='';error=''">{{localize(label)}}</button>
  </nav>
  <ModelReport v-if="tab==='judge'" :pid="project.id" judge-only/>
  <template v-if="tab==='blind'&&!project.assignment">
   <ModelReport v-if="project.revealed_at" :pid="project.id"/>
   <section class="form-panel" v-if="!project.revealed_at">
    <h2>{{localize(tasks.length?'评审进度':'尚无评审任务')}}</h2>
    <p v-if="team.issued.length">{{lang==='en'?'Returned':'已回收'}} {{team.reviewers.length}} / {{team.issued.length}} · {{lang==='en'?'Pending decisions':'待仲裁'}} {{team.differences.filter((d:Row)=>!d.decision).length}}</p>
    <p v-else-if="tasks.length">{{localize('已提交')}} {{tasks.filter(t=>t.review?.status==='completed').length}} / {{tasks.length}}<span v-if="pending"> · {{lang==='en'?'Pending':'待检查'}} {{pending}}</span></p>
    <div class="manager-actions">
     <button v-if="tasks.length" class="primary" @click="reveal">{{localize('冻结并揭盲')}}</button>
     <button v-if="team.issued.length" class="secondary" @click="emit('navigate','research')">{{localize('前往多人协作')}}</button>
     <button v-else class="secondary" @click="emit('navigate',tasks.length?'checks':'import')">{{localize(tasks.length?'检查评审结果':'前往导入材料')}}</button>
    </div>
    <p v-if="tasks.length">{{localize('揭盲后评分只读，可比较模型、导出图表和研究方法。')}}</p>
   </section>
   <details class="form-panel" v-else><summary>{{lang==='en'?'Unblinding key':'揭盲对照表'}} · {{when(project.revealed_at)}}</summary>
     <div class="table-scroll"><table><thead><tr><th>{{localize('样本')}}</th><th>{{localize('匿名回答')}}</th><th>{{localize('原编号')}}</th><th>{{localize('A 来源列')}}</th><th>{{localize('B 来源列')}}</th><th>{{localize('模型字段')}}</th></tr></thead><tbody>
      <tr v-for="r in mapping"><td>{{r.sample_id}}</td><td>{{r.response_id}}</td><td>{{r.source_id}}</td><td>{{r.A}}</td><td>{{r.B}}</td><td>{{r.model}}</td></tr>
     </tbody></table></div>
   </details>
  </template>
  <section class="form-panel" v-if="tab==='checklist'||tab==='records'">
    <div class="section-heading">
     <h2>{{localize(tab==='checklist'?'评分清单与指标统计':'本地评审记录')}}</h2>
     <select style="width:auto" :aria-label="localize('评价来源')" v-model="basis"><option value="latest">{{localize('最新人工评价（复核优先）')}}</option><option value="original">{{localize('原始人工评价')}}</option></select>
    </div>
    <p v-if="team.issued.length">{{localize('本页仅含本机评分。回传和仲裁结果请下载')}} <button class="text-button" @click="tab='team'">{{localize('多人 Excel')}}</button>{{localize('。')}}</p>
    <p v-else-if="pending">{{pending}} {{lang==='en'?'pending; missing ratings remain blank.':'条待检查，未评分项留空。'}}</p>
    <div v-if="tab==='checklist'" class="manager-actions">
      <label class="compact-check"><input v-model="drafts" type="checkbox"/>{{localize('统计包含草稿')}}</label>
      <button class="primary" @click="checklist">{{localize('下载清单 Excel')}}</button>
      <button class="secondary" @click="emit('navigate','checklist')">{{localize('查看清单')}}</button>
    </div>
    <template v-else>
      <div class="export-list">
       <button v-for="[fmt,label,description,file] in formats" @click="exportFile(fmt,file)">
        <Download :size="21"/><div><strong>{{localize(label)}}</strong><p>{{fmt==='zip'&&project.revealed_at?(lang==='en'?'Effective ratings, figures, methods and reproduction script':'有效评分、图表、研究方法与复现脚本'):localize(description)}}</p></div><span>.{{fmt}}</span>
       </button>
      </div>
      <label v-if="project.revealed_at" class="compact-check"><input v-model="raw" type="checkbox"/>{{localize('在 ZIP 中包含原始导入文件（可能含身份信息）')}}</label>
    </template>
  </section>
  <template v-if="tab==='team'&&!project.assignment">
     <section class="form-panel"><div class="section-heading"><h2>{{localize('评审一致性')}}</h2>
      <button class="secondary" :disabled="!team.reviewers.length" @click="run(()=>request(base+'/team.xlsx',undefined,'reviewers.xlsx'))">{{localize('下载多人 Excel')}}</button></div>
      <details class="info"><summary>{{localize('ⓘ 统计口径')}}</summary>
      <p>{{localize('仅比较回传包，本地负责人评分单独保留。每项至少需要两位评审者，排除有缺失、不适用或无法判断的任务。多选仅比较选项集合，无法计算时显示「—」。')}}</p>
      </details>
      <div v-if="team.reviewers.length<2" class="manager-actions"><span>{{localize('至少回收两份评分后可比较一致性')}}</span><button class="secondary" @click="emit('navigate','research')">{{localize('前往多人协作')}}</button></div>
      <div v-if="team.reviewers.length>=2" class="table-scroll"><table><thead><tr><th>{{localize('指标')}}</th><th>{{localize('有效任务')}}</th><th>{{localize('完全一致率')}}</th><th>{{localize('方法')}}</th><th>{{localize('系数')}}</th><th>{{localize('线性加权 κ')}}</th><th>{{localize('二次加权 κ')}}</th></tr></thead><tbody>
       <tr v-for="m in team.metrics"><td>{{localize(m.metric)}}</td><td>{{m.n}}</td><td>{{m.exact==null?'—':(100*m.exact).toFixed(1)+'%'}}</td><td>{{localize(m.method)}}</td><td>{{value(m.value)}}</td><td>{{value(m.weighted)}}</td><td>{{value(m.quadratic??null)}}</td></tr>
      </tbody></table></div>
     </section>
  </template>
  </fieldset>
 </div>
</template>
<style scoped src="./project-actions.css"></style>
