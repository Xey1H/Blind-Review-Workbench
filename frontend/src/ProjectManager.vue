<script setup lang="ts">
import { computed, ref, onMounted } from 'vue'
import { Archive, Download, Users, Files, Eye, RotateCcw, Upload, CheckCircle2 } from 'lucide-vue-next'

type Row=Record<string,any>
const props=defineProps<{project:Row|null,tasks:Row[],ask:(options:any)=>Promise<string|null>}>()
const emit=defineEmits(['open','refresh','locate'])
const base=props.project?'/projects/'+props.project.id:''
const tab=ref(props.project?.assignment?'team':'storage')
const loading=ref(false), error=ref(''), status=ref(''), name=ref(''), mode=ref('template')
const count=ref(Math.min(10,props.tasks.length)), search=ref(''), page=ref(0), specialty=ref('')
const team=ref<Row>({issued:[],reviewers:[],metrics:[],differences:[]})
const trash=ref<Row[]>([]), snapshots=ref<Row[]>([]), mapping=ref<Row[]>([])
const last=computed(()=>props.project?.imports?.at(-1))
const tabs=computed(()=>[
 {id:'storage',label:'备份与恢复',icon:Archive},
 {id:'team',label:props.project?.assignment?'回传评分':'多人评审',icon:Users},
 ...props.project?.assignment?[]:[{id:'data',label:'材料与复制',icon:Files},{id:'blind',label:'揭盲',icon:Eye}]
])
const rows=computed(()=>props.tasks.filter(t=>(!specialty.value||t.specialty===specialty.value)&&
 [t.sample_id,t.response_id,t.question,t.response,t.response_b].join(' ').toLowerCase().includes(search.value.trim().toLowerCase())))
const specialties=computed(()=>[...new Set(props.tasks.map(t=>t.specialty).filter(Boolean))])
const when=(time:string|number)=>new Date(time).toLocaleString('zh-CN')
const value=(n:number|null)=>n==null?'—':n.toFixed(3)
const drafts=ref<Row>({})
const taskMap=computed(()=>new Map(props.tasks.map(t=>[t.id,t])))
const outstanding=computed(()=>team.value.differences.filter((d:Row)=>!d.decision))
const history=ref(false)
const conflicts=computed(()=>history.value?team.value.differences:outstanding.value)
async function run(fn:()=>Promise<void>){
 if(loading.value)return
 loading.value=true;error.value='';status.value=''
 try{await fn()}catch(e:any){error.value=e.message}finally{loading.value=false}
}
async function request(path:string,body?:Row|FormData,filename?:string){
 const options:RequestInit=body instanceof FormData?{method:'POST',body}:body?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}:{}
 const r=await fetch('/api'+path,{...options,cache:'no-store'})
 if(!r.ok){
  const data=await r.json().catch(()=>({}))
  throw new Error(typeof data.detail==='string'?data.detail:'操作失败，请检查文件和服务状态')
 }
 if(!filename)return r.json()
 const a=document.createElement('a')
 a.href=URL.createObjectURL(await r.blob());a.download=filename;a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),1000)
 status.value='已生成 '+filename
}
async function reload(){
 if(!base){trash.value=await request('/trash');return}
 snapshots.value=await request(base+'/snapshots')
 if(!props.project?.assignment){
  team.value=await request(base+'/team')
  for(const d of team.value.differences)drafts.value[d.key]??={reviewer:'',reason:''}
  if(props.project?.revealed_at)mapping.value=await request(base+'/mapping')
 }
}
function upload(e:Event,merge=false){
 const input=e.target as HTMLInputElement
 const file=input.files?.[0];input.value=''
 if(!file)return
 run(async()=>{
  const data=new FormData();data.append('file',file)
  const r=await request(merge?base+'/merge':'/restore',data)
  if(!merge){emit('open',r.id);return}
  status.value='已合并 '+r.reviewer+' 的独立评分';await reload();emit('refresh')
 })
}
async function confirm(title:string,message:string,confirmLabel:string,expected?:string){
 return await props.ask({title,message,confirmLabel,...(expected?{expected,inputLabel:'项目名称'}:{})})!==null
}
function manageTrash(p:Row,purge=false){
 run(async()=>{
  if(purge&&!await confirm('永久删除','原始文件、附件、本地快照和评审记录都将删除。外部下载的备份不受影响。','永久删除',p.name))return
  await request('/trash/'+p.id,{purge,name:p.name})
  await reload();emit('refresh')
  status.value=purge?'项目已永久删除':'项目已恢复至首页'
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
  if(!await confirm('撤回任务包','撤回后 '+reviewer+' 的原回传包将无法合并，项目材料与量表仍保持锁定。','撤回任务'))return
  await request(base+'/withdraw',{reviewer})
  await reload();status.value='已撤回 '+reviewer
 })
}
function decide(d:Row){
 run(async()=>{
  await request(base+'/decision',{key:d.key,...drafts.value[d.key]})
  delete drafts.value[d.key]
  status.value='已记录仲裁意见';await reload()
 })
}
function reveal(){
 run(async()=>{
  if(!await confirm('冻结评价并揭盲','揭盲后本项目无法再评分、复核或合并。系统会先保存本地快照。请输入完整项目名称。','确认揭盲',props.project?.name))return
  await request(base+'/reveal',{name:props.project?.name})
  mapping.value=await request(base+'/mapping')
  emit('refresh');await reload()
 })
}
function undo(){
 run(async()=>{
  if(!await confirm('撤销最后一批导入','将移除本批 '+last.value.count+' 条任务，撤销前自动保存快照。','撤销导入'))return
  await request(base+'/undo-import',{token:last.value.token})
  await reload();emit('refresh');status.value='已撤销最后一批'
 })
}
onMounted(()=>run(reload))
</script>
<template>
 <div class="project-manager" :aria-busy="loading">
  <div class="page-heading"><div><h1>{{project?'项目管理与协作':'导入与回收站'}}</h1>
   <p v-if="project">{{project.name}} · {{tasks.length}} 条任务 · {{project.revealed_at?'已揭盲，评价只读':project.assignment?'独立评审任务':project.pilot?'预评审':'盲评中'}}</p>
  </div></div>
  <nav v-if="project" aria-label="项目管理">
   <button v-for="t in tabs" :key="t.id" :aria-pressed="tab===t.id" @click="tab=t.id;status='';error=''"><component :is="t.icon" :size="16"/>{{t.label}}</button>
  </nav>
  <p v-if="error" role="alert" class="notice warning">{{error}}</p>
  <p v-else-if="status||loading" role="status" class="notice">{{loading?'正在处理…':status}}</p>
  <fieldset :disabled="loading">
   <template v-if="!project">
    <section class="form-panel">
     <h2>打开项目文件</h2><p>选择项目备份（.bioreview）或负责人发来的匿名任务包（.brtask）。导入会新建项目，保留现有数据。</p>
     <label class="file-select"><Upload :size="18"/>选择本地文件<input type="file" accept=".bioreview,.brtask" @change="upload($event)"/></label>
    </section>
    <section class="form-panel">
     <h2>回收站 · {{trash.length}}</h2><p v-if="!trash.length">回收站为空</p>
     <div v-for="p in trash" :key="p.id" class="manager-row"><strong>{{p.name}}</strong><span>{{when(p.deleted_at)}}</span>
      <button class="secondary" @click="manageTrash(p)">恢复</button><button class="text-button" @click="manageTrash(p,true)">永久删除</button>
     </div>
    </section>
   </template>
   <template v-else-if="tab==='storage'">
    <section class="form-panel">
     <h2>项目备份</h2><p>保存材料、附件、评分、复核历史、量表和协作记录。文件未加密，请妥善保管。换电脑后从首页「导入与回收站」恢复。</p>
     <button class="primary" @click="run(()=>request(base+'/backup',undefined,'BioReview-'+project!.id.slice(0,8)+'.bioreview'))"><Download :size="16"/>下载项目备份</button>
    </section>
    <section class="form-panel">
     <div class="section-heading"><h2>本机快照</h2><button class="secondary" @click="run(async()=>{snapshots=await request(base+'/snapshots',{});status='已保存本机快照'})">保存快照</button></div>
     <p>每完成 20 条、完成全部任务时，以及首次分发、合并、撤销导入和揭盲前自动保存。保留最近 5 份，恢复时会建立独立副本。</p>
     <div v-for="s in snapshots" :key="s.id" class="manager-row"><strong>{{when(s.time*1000)}}</strong><span>{{(s.size/1024).toFixed(1)}} KB</span>
      <button class="secondary" @click="run(async()=>emit('open',(await request(base+'/snapshots/'+s.id,{})).id))"><RotateCcw :size="15"/>恢复为副本</button>
     </div>
    </section>
   </template>
   <template v-else-if="tab==='data'">
    <section class="form-panel"><h2>复制项目</h2>
     <p>保留量表和书签，清空评分、附件与协作记录。预评审从现有任务随机抽样，结果单独保存。</p>
     <div class="manager-actions"><select v-model="mode" aria-label="复制范围"><option value="template">仅配置</option><option value="materials">配置与全部任务</option><option value="pilot">抽样预评审</option></select>
      <input v-if="mode==='pilot'" v-model.number="count" type="number" min="1" :max="tasks.length" aria-label="抽样数量"/>
      <button class="primary" @click="run(async()=>emit('open',(await request(base+'/copy',{mode,count})).id))">创建副本</button>
     </div>
    </section>
    <section class="form-panel">
     <div class="section-heading"><h2>材料管理 · {{rows.length}} / {{tasks.length}}</h2><button v-if="!project.locked&&last" class="secondary" @click="undo">撤销最后一批导入</button></div>
     <p v-if="project.imports?.length">{{project.imports.length}} 个批次 · 最近导入 {{last.count}} 条</p>
     <div class="manager-actions"><input v-model="search" type="search" placeholder="搜索编号、问题或回答" @input="page=0"/><select v-model="specialty" aria-label="专科" @change="page=0"><option value="">全部专科</option><option v-for="s in specialties">{{s}}</option></select></div>
     <div v-for="r in rows.slice(page*25,page*25+25)" :key="r.id" class="manager-row"><strong>{{r.sample_id}} / {{r.response_id}}</strong><span>{{r.question}}</span><button class="text-button" @click="emit('locate',r.id)">定位并返回项目</button></div>
     <div v-if="rows.length>25" class="manager-actions"><button class="secondary" :disabled="!page" @click="page--">上一页</button>{{page+1}} / {{Math.ceil(rows.length/25)}}<button class="secondary" :disabled="(page+1)*25>=rows.length" @click="page++">下一页</button></div>
    </section>
   </template>
   <template v-else-if="tab==='team'">
    <section v-if="project.assignment" class="form-panel">
     <h2>回传独立评分 · {{project.assignment.reviewer}}</h2>
     <p>完成全部任务并清除待复核标记后，下载结果包并交给负责人。仅回传最新人工评价。</p>
     <button class="primary" @click="run(()=>request(base+'/return',undefined,project!.assignment.reviewer+'.brresult'))"><Download :size="16"/>下载回传包</button>
    </section>
    <template v-else>
     <section class="form-panel">
      <h2>离线分发 · 已回收 {{team.reviewers.length}} / {{team.issued.length}}</h2>
      <p>为每位评审者使用不同编号。任务包会替换样本与回答编号，保留正文和量表，请自行检查正文中的身份信息。评审者从首页导入后，在此页回传。</p>
      <form v-if="!project.revealed_at" class="manager-actions" @submit.prevent="issue">
       <input v-model="name" placeholder="评审者编号，如 R002" required maxlength="48"/>
       <button class="primary" :disabled="!name.trim()||!tasks.length">生成任务包</button>
       <label class="file-select"><Upload :size="16"/>合并结果包<input type="file" accept=".brresult" @change="upload($event,true)"/></label>
      </form>
      <div v-for="item in team.issued" :key="item.name" class="manager-row"><strong>{{item.name}}</strong><span>{{item.received?'已回收':'待回收'}}</span>
       <template v-if="!item.received"><button class="text-button" @click="name=item.name;issue()">重新下载</button><button class="text-button" @click="withdraw(item.name)">撤回</button></template><CheckCircle2 v-else :size="18"/>
      </div>
     </section>
     <section class="form-panel"><div class="section-heading"><h2>评审一致性</h2>
      <button class="secondary" :disabled="!team.reviewers.length" @click="run(()=>request(base+'/team.xlsx',undefined,'reviewers.xlsx'))">导出多人 Excel</button></div>
      <p>仅比较回传包，本地负责人评分单独保留。每项至少需要两位评审者，排除有缺失、不适用或无法判断的任务。多选仅比较选项集合，无法计算时显示「—」。</p>
      <div v-if="team.reviewers.length>=2" class="table-scroll"><table><thead><tr><th>指标</th><th>有效任务</th><th>完全一致率</th><th>方法</th><th>系数</th><th>线性加权 κ</th></tr></thead><tbody>
       <tr v-for="m in team.metrics"><td>{{m.metric}}</td><td>{{m.n}}</td><td>{{m.exact==null?'—':(100*m.exact).toFixed(1)+'%'}}</td><td>{{m.method}}</td><td>{{value(m.value)}}</td><td>{{value(m.weighted)}}</td></tr>
      </tbody></table></div>
     </section>
     <section v-if="team.differences.length" class="form-panel">
      <h2>分歧仲裁 · 剩余 {{outstanding.length}} / {{team.differences.length}} 项</h2><p>回收全部结果后再仲裁。开始仲裁后不能新增评审者。</p>
      <label class="compact-check"><input v-model="history" type="checkbox"/>显示已仲裁</label><div v-for="d in conflicts" :key="d.key" class="decision">
       <strong>{{d.sample}} / {{d.response}} · {{d.metric}}</strong>
       <p>{{taskMap.get(d.task)?.question}}</p>
       <details><summary>查看回答和参考证据</summary><p>{{taskMap.get(d.task)?.response}}</p><p v-if="taskMap.get(d.task)?.response_b">B · {{taskMap.get(d.task)?.response_b}}</p><p>{{taskMap.get(d.task)?.evidence}}</p></details>
       <div v-for="(reviewer,i) in team.reviewers">{{reviewer}} · {{d.values[i]??'未评分'}}　{{d.reasons?.[i]}}</div>
       <p v-if="d.decision">已采用 {{d.decision.reviewer}} · {{d.decision.reason}}</p>
       <div v-else-if="team.issued.length===team.reviewers.length" class="manager-actions">
        <select v-model="drafts[d.key].reviewer" aria-label="采用评分"><option disabled value="">选择评审者</option><option v-for="r in team.reviewers" :value="r">采用 {{r}}</option></select>
        <input v-model="drafts[d.key].reason" placeholder="仲裁理由"/><button class="secondary" :disabled="!drafts[d.key].reviewer||!drafts[d.key].reason?.trim()" @click="decide(d)">保存仲裁</button>
       </div>
      </div>
     </section>
    </template>
   </template>
   <section v-else class="form-panel">
    <h2>{{project.revealed_at?'揭盲对照':'冻结评价并揭盲'}}</h2>
    <template v-if="!project.revealed_at"><p>完成本地评审或所有分发任务，处理待复核标记与多人分歧后，可查看原始回答编号、回答列和模型字段。揭盲后评分只读。</p>
     <button class="primary" :disabled="!tasks.length" @click="reveal">冻结并揭盲</button></template>
    <template v-else><p>{{when(project.revealed_at)}} · 对照表已加入 Excel 导出。未提供来源的字段留空。</p>
     <div class="table-scroll"><table><thead><tr><th>样本</th><th>匿名回答</th><th>原编号</th><th>A 来源列</th><th>B 来源列</th><th>模型字段</th></tr></thead><tbody>
      <tr v-for="r in mapping"><td>{{r.sample_id}}</td><td>{{r.response_id}}</td><td>{{r.source_id}}</td><td>{{r.A}}</td><td>{{r.B}}</td><td>{{r.model}}</td></tr>
     </tbody></table></div>
    </template>
   </section>
  </fieldset>
 </div>
</template>

<style scoped>
.project-manager{max-width:1120px;margin:auto;overflow-wrap:anywhere}
nav,.manager-actions,.manager-row{display:flex;align-items:center;flex-wrap:wrap;gap:12px}
nav{border-bottom:1px solid var(--border);margin-bottom:22px;gap:8px}
nav button{padding:12px 16px;color:var(--muted);border-bottom:2px solid transparent}
nav button[aria-pressed=true]{color:var(--accent);border-color:currentColor;font-weight:700}
fieldset{min-width:0;padding:0;margin:0;border:0}
section p{line-height:1.8;color:var(--muted);margin:10px 0 18px}
.manager-actions{margin:14px 0}
.manager-actions :is(input,select){width:auto;max-width:100%}
.manager-row,.decision{border-top:1px solid var(--border);padding:15px 0}
.manager-row>span{flex:1 1 160px;color:var(--muted)}
.project-manager .file-select{display:inline-flex;flex-direction:row;align-items:center;gap:8px;position:relative;padding:11px 16px;border:1px solid var(--border);border-radius:5px;color:var(--accent);cursor:pointer}
.file-select input{position:absolute;inset:0;opacity:0;width:100%;cursor:pointer}
.file-select:focus-within{outline:2px solid var(--accent)}
.table-scroll{max-height:55vh;overflow:auto}
table{width:100%}
.decision>div{line-height:1.9}
@media(max-width:650px){nav button{padding:10px 6px}.manager-actions :is(input,select){width:100%}}
</style>
