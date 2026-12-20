<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {computed,ref,onMounted} from 'vue'
import {Download,Upload,CheckCircle2} from 'lucide-vue-next'
import {useProjectAction,when,type Row,type Ask} from './useProjectAction'
import {useWorkspace} from './useWorkspace'
const {lang}=useWorkspace()
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const props=defineProps<{project:Row,tasks:Row[],ask:Ask}>()
const emit=defineEmits(['refresh','navigate'])
const base='/projects/'+props.project.id
const {loading,error,status,run,request,confirm}=useProjectAction(props.ask)
const name=ref(''),names=ref(''),overlap=ref(2),repeat=ref(0),due=ref(''),gold=ref(false)
const team=ref<Row>({issued:[],reviewers:[],metrics:[],differences:[]})
const deadline=computed(()=>{
 const date=props.project?.due
 if(!date)return ''
 const days=Math.ceil((new Date(date+'T23:59:59').getTime()-Date.now())/86400000)
 return date+(days<=0?localize(' · 已到期'):days<=3?localize(' · 即将到期'):'')
})
function allocate(){
 run(async()=>{
  if(!await confirm('确认均衡分配','生成后材料、量表和分配名单会锁定。请确认已检查正文中的个人与模型身份信息。','生成任务包'))return
  await request(base+'/allocate',{names:names.value.trim().split(/[，,\s]+/),overlap:overlap.value,repeat:repeat.value,due:due.value,gold:gold.value},'assignments.zip')
  await reload();emit('refresh')
 })
}
const drafts=ref<Row>({})
const taskMap=computed(()=>new Map(props.tasks.map(t=>[t.id,t])))
const outstanding=computed(()=>team.value.differences.filter((d:Row)=>!d.decision))
const history=ref(false)
const conflicts=computed(()=>history.value?team.value.differences:outstanding.value)
async function reload(){
 if(props.project.assignment)return
 team.value=await request(base+'/team')
 for(const d of team.value.differences)drafts.value[d.key]??={reviewer:'',reason:''}
}
function upload(e:Event){
 const input=e.target as HTMLInputElement
 const file=input.files?.[0];input.value=''
 if(!file)return
 run(async()=>{
  const data=new FormData();data.append('file',file)
  const r=await request(base+'/merge',data)
  status.value=localize(r.progress?'已更新 {reviewer} 的进度':'已合并 {reviewer} 的独立评分',{reviewer:r.reviewer});await reload();emit('refresh')
 })
}
function issue(){
 run(async()=>{
  if(!props.project?.locked&&!await confirm('分发前确认','分发后将锁定项目材料和量表。请检查正文、参考资料及指标描述中的身份信息。','锁定并生成'))return
  await request(base+'/assign',{reviewer:name.value.trim()},name.value.trim()+'.brtask')
  name.value='';await reload();emit('refresh')
 })
}
function withdraw(reviewer:string){
 run(async()=>{
  if(!await confirm('撤回任务包',localize('撤回后 {reviewer} 的原回传包将无法合并，项目材料与量表仍保持锁定。',{reviewer}),'撤回任务'))return
  await request(base+'/withdraw',{reviewer})
  await reload();emit('refresh');status.value=localize('已撤回 {reviewer}',{reviewer})
 })
}
function decide(d:Row){
 run(async()=>{
  await request(base+'/decision',{key:d.key,...drafts.value[d.key]})
  delete drafts.value[d.key]
  status.value='已记录仲裁意见';await reload();emit('refresh')
 })
}
onMounted(()=>run(reload))
</script>
<template>
 <div class="project-manager" :aria-busy="loading">
  <p v-if="error" role="alert" class="notice warning">{{localize(error)}}</p>
  <p v-else-if="status||loading" role="status" class="notice">{{localize(loading?'正在处理…':status)}}</p>
  <fieldset :disabled="loading">
    <section v-if="project.assignment" class="form-panel">
     <h2>{{localize('回传独立评分 · ')}}{{project.assignment.reviewer}}</h2>
     <p>{{localize('完成全部任务并清除待复核标记后，下载结果包并交给负责人。仅回传最新人工评价。')}}</p>
     <button class="primary" @click="run(()=>request(base+'/return',undefined,project!.assignment.reviewer+'.brresult'))"><Download :size="16"/>{{localize('下载回传包')}}</button>
     <button class="secondary" @click="run(()=>request(base+'/progress',undefined,project!.assignment.reviewer+'.brprogress'))">{{localize('导出进度（不含评分）')}}</button>
    </section>
    <template v-else>
     <section class="form-panel">
      <h2>{{localize('离线分发')}}<span v-if="team.issued.length">{{localize(' · 已回收 ')}}{{team.reviewers.length}} / {{team.issued.length}}</span></h2>
      <p>{{localize('每人一个编号。分发前请核对正文和量表中的身份信息。')}}</p>
      <details v-if="!team.issued.length&&!project.revealed_at&&!project.allocation"><summary>{{localize('按每题人数均衡分配')}}</summary>
       <p>{{localize('每位评审者收到不同子集。重复题只用于自身一致性检查。回收后按两人共同评过的题计算一致性。')}}</p>
       <label>{{localize('全部评审者编号，用逗号分隔')}}<input v-model="names" placeholder="R01, R02, R03"/></label>
       <div class="manager-actions"><label>{{localize('每题人数')}}<input type="number" min="1" v-model.number="overlap"/></label><label>{{localize('每人重复题数')}}<input type="number" min="0" v-model.number="repeat"/></label><label>{{localize('截止日期')}}<input type="date" v-model="due"/></label></div>
       <label class="compact-check"><input type="checkbox" v-model="gold"/>{{localize('将负责人已提交的本地评分冻结为金标准，仅用于质量检查')}}</label>
       <button class="primary" @click="allocate" :disabled="!names.trim()">{{localize('下载分配包 ZIP')}}</button>
      </details>
      <p v-if="deadline">{{localize('截止日期 ')}}{{deadline}}</p>
      <p v-if="team.issued.length">{{localize('进度以最近一次回传为准。')}}</p>
      <form v-if="!project.revealed_at"  class="manager-actions" @submit.prevent="issue">
       <input v-model="name" :placeholder="localize('评审者编号，如 R002')" required maxlength="48"/>
       <button class="primary" :disabled="!name.trim()||!tasks.length">{{localize('生成任务包')}}</button>
       <label v-if="team.issued.length" class="file-select"><Upload :size="16"/>{{localize('合并结果或进度')}}<input type="file" accept=".brresult,.brprogress" @change="upload($event)"/></label>
      </form>
      <div v-for="item in team.issued" :key="item.name" class="manager-row"><strong>{{item.name}}</strong><progress :value="item.done" :max="item.total"></progress><span>{{item.done}} / {{item.total}} · {{item.received?localize('已回收'):item.time?when(item.time):localize('待回收')}}</span>
       <template v-if="!item.received"><button class="text-button" @click="name=item.name;issue()">{{localize('重新下载')}}</button><button class="text-button" @click="withdraw(item.name)">{{localize('撤回')}}</button></template><CheckCircle2 v-else :size="18"/>
      </div>
     </section>
     <section class="form-panel" v-if="team.quality?.length"><h2>{{localize('质量检查')}}</h2><details v-for="row in team.quality"><summary>{{row.reviewer}} · {{label('平均 / 中位秒数','Mean / median seconds')}} {{row.mean?.toFixed(1)}} / {{row.median}}</summary><p>{{row.fast_cases?.join(', ')}}</p><p v-for="(stats,key) in row.distribution">{{localize(String(key))}} · μ {{stats.mean.toFixed(2)}} · {{label('满分率','Ceiling')}} {{(stats.ceiling*100).toFixed(1)}}% <span v-if="stats.offset!=null"> · {{label('相对其他评审者均值差','Mean shift vs peers')}} {{stats.offset.toFixed(2)}}</span> {{stats.ceiling>.9||stats.outlier?'⚠':''}}</p></details>
      <details class="info"><summary>{{localize('ⓘ 统计口径')}}</summary><p>{{localize('重复题与金标准按有效指标逐项比较，显示一致项数 / 可比较项数。短时作答仅供复查。')}}</p></details>
      <div class="table-scroll"><table><thead><tr><th>{{localize('评审者')}}</th><th>{{localize('用时（秒）')}}</th><th>{{label('快评','Fast')}}</th><th>{{localize('重复题一致')}}</th><th>{{localize('金标准一致')}}</th></tr></thead><tbody><tr v-for="row in team.quality"><td>{{row.reviewer}}</td><td>{{row.seconds??'—'}}</td><td>{{row.fast??'—'}}</td><td>{{row.repeat}}</td><td>{{row.gold}}</td></tr></tbody></table></div>
     </section>
     <button class="secondary" v-if="team.reviewers.length" @click="emit('navigate','team-report')">{{localize('查看一致性与导出')}}</button>
     <section v-if="team.differences.length" class="form-panel">
      <h2>{{localize('分歧仲裁 · 剩余 ')}}{{outstanding.length}} / {{team.differences.length}}{{localize(' 项')}}</h2><p>{{localize('回收全部结果后再仲裁。开始仲裁后不能新增评审者。')}}</p>
      <div v-if="outstanding.length&&team.issued.length===team.reviewers.length" class="button-row"><button v-for="round in ['tie','delphi']" @click="run(async()=>{await request(base+'/expert',{round},round+'.brtask');await reload()})">{{round==='tie'?label('分歧盲审包','Tie-breaker'):label('德尔菲二轮','Delphi round 2')}}</button></div>
      <label class="compact-check"><input v-model="history" type="checkbox"/>{{localize('显示已仲裁')}}</label><div v-for="d in conflicts" :key="d.key" class="decision">
       <strong>{{d.sample}} / {{d.response}} · {{localize(d.metric)}}</strong>
       <p>{{taskMap.get(d.task)?.question}}</p>
       <details><summary>{{localize('查看回答和参考证据')}}</summary><p>{{taskMap.get(d.task)?.response}}</p><p v-if="taskMap.get(d.task)?.response_b">B · {{taskMap.get(d.task)?.response_b}}</p><p>{{taskMap.get(d.task)?.evidence}}</p></details>
       <div v-for="(reviewer,i) in d.reviewers">{{reviewer}} · {{d.values[i]??localize('未评分')}}　{{d.reasons?.[i]}}</div>
       <p v-for="expert in d.opinions">{{expert.round}} · {{expert.rating?.value}} · {{expert.rating?.reason}}</p>
       <p v-if="d.decision">{{localize('已采用 ')}}{{d.decision.reviewer}} · {{d.decision.reason}}</p>
       <div v-else-if="team.issued.length===team.reviewers.length" class="manager-actions">
        <select v-model="drafts[d.key].reviewer" :aria-label="localize('采用评分')"><option disabled value="">{{localize('选择评审者')}}</option><option value="@consensus">{{label('自定义共识','Consensus')}}</option><option v-for="r in d.reviewers" :value="r">{{localize('采用 ')}}{{r}}</option></select>
        <input v-if="drafts[d.key].reviewer==='@consensus'" v-model="drafts[d.key].value" :placeholder="label('共识分值','Consensus value')"/><label><input type="checkbox" v-model="drafts[d.key].merge_annotations"/>{{label('合并标注','Merge annotations')}}</label><input v-model="drafts[d.key].reason" :placeholder="localize('仲裁理由')"/><button class="secondary" :disabled="!drafts[d.key].reviewer||!drafts[d.key].reason?.trim()" @click="decide(d)">{{localize('保存仲裁')}}</button>
       </div>
      </div>
     </section>
    </template>
  </fieldset>
 </div>
</template>
<style scoped src="./project-actions.css"></style>
