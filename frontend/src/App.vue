<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Activity, LayoutGrid, Upload, SlidersHorizontal, BookOpen, ClipboardCheck, Download, Settings, Plus, Search, ArrowRight, ChevronRight, ChevronLeft, MoreHorizontal, ShieldCheck, FolderOpen, FileText, X, Check, CheckCircle2, Flag, CircleHelp, ArrowUp, ArrowDown, Trash2, Monitor, Database, FlaskConical, Copy, Highlighter, Sparkles, LoaderCircle, PanelLeftClose, Maximize2, Minimize2, Sun, Moon, Columns2, PanelLeftOpen, ChevronDown } from 'lucide-vue-next'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import { messages } from './i18n'
import Conversation from './Conversation.vue'
import StudyOptions from './StudyOptions.vue'
import ImportTools from './ImportTools.vue'
import HomeDashboard from './HomeDashboard.vue'
import MetricWizard from './MetricWizard.vue'
import TranslationToolbar from './TranslationToolbar.vue'
import TeamReview from './TeamReview.vue'
import ProjectLibrary from './ProjectLibrary.vue'
import SoftwareUpdate from './SoftwareUpdate.vue'
import MaterialHistory from './MaterialHistory.vue'
import ProjectSettings from './ProjectSettings.vue'
import ReportCenter from './ReportCenter.vue'
import ReviewChecklist from './ReviewChecklist.vue'
import ReviewRecord from './ReviewRecord.vue'
import {filteredRows,adjacentIndex,ratingProblem} from './reviewFlow'
import {useOverlayFocus} from './useOverlayFocus'

type Obj = Record<string, any>
const route=useRoute(), router=useRouter()
const lang=ref<'zh'|'en'>((localStorage.getItem('bioreview-language') as 'en')||'zh')
const t=(key:PropertyKey)=>messages[lang.value][key as keyof typeof messages.zh]||String(key)
const page=computed(()=>String(route.params.page||'projects'))
const nav=[{id:'projects',icon:LayoutGrid},{id:'import',icon:Upload},{id:'config',icon:SlidersHorizontal},{id:'workbench',icon:BookOpen},{id:'checks',icon:ClipboardCheck},{id:'export',icon:Download}]
const reviewerOnly=ref(false)
const projects=ref<Obj[]>([]), current=ref<Obj|null>(null), taskList=ref<Obj[]>([]), presets=ref<Obj>({metrics:[],templates:{},custom_templates:{}})
const selectedId=ref(new URLSearchParams(location.search).get('project')||String(route.query.project||localStorage.getItem('bioreview-project')||'')), loading=ref(false), busy=ref(false), toast=ref(''), error=ref(''), search=ref(''), tab=ref('all'), standardsOpen=ref(false), modal=ref(false), menu=ref('')
const newForm=ref({name:'',description:'',reviewer_id:'R001',template:'clinical'})
const position=ref(0), filter=ref('all'), review=ref<Obj>({ratings:{},notes:'',annotations:[],flag:false,status:'draft'}), saveState=ref(''), recheck=ref(false), opinion=ref('')
const searchOpen=ref(false), searchInput=ref<HTMLInputElement|null>(null)
const recheckOpinionInput=ref<HTMLTextAreaElement|null>(null), recheckError=ref('')
const activeAnnotationId=ref(''), sourceHidden=ref(false), compareAnswers=ref(false)
let annotationTimer:ReturnType<typeof setTimeout>|undefined
const workbenchExpanded=ref(false),completionOpen=ref(false),wizard=ref<InstanceType<typeof MetricWizard>|null>(null),importedCount=ref(0),dragOver=ref(false)
let pendingSaves=0, saveQueue=Promise.resolve()
const translationModes=ref({source:'original',answer:'original'})
const sourceText=computed(()=>['question','context','reference_answer','evidence','references','instructions','rubric','conversation'].map(k=>task.value?.[k]||'').join('\n'))
const answerText=computed(()=>[task.value?.response,task.value?.response_b].filter(Boolean).join('\n'))
function translatedText(scope:'source'|'answer',key:string){return task.value?.translations?.[scope]?.fields?.[key]||''}
function translated(record:Obj){const row=taskList.value.find(t=>t.id===record.task_id);if(row)row.translations={...row.translations,[record.scope]:record}}
watch(translationModes,()=>selectedText.value='',{deep:true})
const fontSize=ref(Math.max(12,Math.min(24,Number(localStorage.getItem('bioreview-font'))||17))), textSearch=ref(''), selectedText=ref(''), selectedAnswer=ref('A'), annotation=ref<Obj>({type:'医学事实错误',severity:'一般',reason:'',evidence:''}), annotationOpen=ref(false), selectionStart=ref(-1)
const build=ref<Obj>({}),importMode=ref<'table'|'generate'>('table'),reportOptions=ref<Obj>({}),balanceAB=ref(true),importErrors=ref<string[]>([]),seed=ref('')
const preview=ref<Obj|null>(null), mapping=ref<Obj>({}), answerFields=ref<string[]>([]), pairwise=ref(false), randomize=ref(false), importName=ref('')
type DialogOptions={title:string,message:string,confirmLabel:string,inputLabel?:string,expected?:string}
const dialog=ref<DialogOptions|null>(null),dialogText=ref('')
let resolveDialog:((value:string|null)=>void)|undefined
function ask(options:DialogOptions){
 if(dialog.value)return Promise.resolve(null)
 dialogText.value=''
 dialog.value=options
 return new Promise<string|null>(resolve=>resolveDialog=resolve)
}
function closeDialog(value:string|null=null){
 dialog.value=null
 resolveDialog?.(value)
 resolveDialog=undefined
}
const dialogValid=computed(()=>!dialog.value?.inputLabel||(dialog.value.expected!==undefined?dialogText.value===dialog.value.expected:!!dialogText.value.trim()))
useOverlayFocus(()=>modal.value||standardsOpen.value||annotationOpen.value||!!dialog.value,'.modal-backdrop .modal',()=>{
 if(dialog.value){closeDialog();return}
 modal.value=false;standardsOpen.value=false;annotationOpen.value=false
})
const config=ref<Obj[]>([]), configDirty=ref(false), templateChoice=ref('clinical'), settings=ref<Obj>({}), consent=ref(false), aiResult=ref<Obj|null>(null), aiOp=ref('evidence'), checkRows=ref<Obj[]>([])
const connectionState=ref<'idle'|'saving'|'testing'|'success'|'error'>('idle'),connectionMessage=ref('')
const connectionPending=computed(()=>connectionState.value==='saving'||connectionState.value==='testing')
let saveTimer:ReturnType<typeof setTimeout>|undefined, toastTimer:ReturnType<typeof setTimeout>|undefined, loadingReview=false
const clone=(v:any)=>JSON.parse(JSON.stringify(v))
async function api(path:string,init:RequestInit={}):Promise<any>{
 const r=await fetch('/api'+path,{...init,headers:init.body instanceof FormData?{}:{'Content-Type':'application/json',...init.headers}})
 if(!r.ok){let msg='HTTP '+r.status;try{const b=await r.json();if(b.detail?.errors)importErrors.value=b.detail.errors;msg=typeof b.detail==='string'?b.detail:b.detail?.message||JSON.stringify(b.detail)}catch{} throw new Error(msg)}
 return r.json()
}
function notify(msg:string){toast.value=msg;clearTimeout(toastTimer);toastTimer=setTimeout(()=>toast.value='',3500)}
async function action(fn:()=>Promise<any>){busy.value=true;error.value='';try{return await fn()}catch(e:any){error.value=e.message;return null}finally{busy.value=false}}
function go(id:string){
 if(id==='team-report'){reportOptions.value={tab:'team'};id='export'}
 else if(id==='export')reportOptions.value={}
 return router.push({path:'/'+id,query:['projects','library','settings'].includes(id)?{}:{project:selectedId.value}})
}
function showReport(options:Obj){
 reportOptions.value=options
 return router.push({path:'/export',query:{project:selectedId.value}})
}
const filteredProjects=computed(()=>projects.value.filter(p=>(p.name+' '+p.description).toLowerCase().includes(search.value.toLowerCase())&&(tab.value==='all'||(tab.value==='finished'?p.total>0&&p.completed===p.total:p.completed<p.total||p.total===0))))
const total=computed(()=>projects.value.reduce((n,p)=>n+p.total,0)), completed=computed(()=>projects.value.reduce((n,p)=>n+p.completed,0))
const task=computed(()=>taskList.value[position.value])
const progress=computed(()=>taskList.value.length?Math.round(taskList.value.filter(t=>t.review?.status==='completed').length/taskList.value.length*100):0)
const filteredTasks=computed(()=>filteredRows(taskList.value,filter.value))
const filteredPosition=computed(()=>filteredTasks.value.findIndex(t=>t.index===position.value))
const previousIndex=computed(()=>adjacentIndex(filteredTasks.value,position.value,-1))
const nextIndex=computed(()=>adjacentIndex(filteredTasks.value,position.value,1))
const canEditReview=computed(()=>!!task.value&&!task.value.frozen&&(!(task.value.human_locked||task.value.revised_review)||recheck.value))
const doneCount=computed(()=>taskList.value.filter(t=>t.review?.status==='completed').length)
const submitLabel=computed(()=>task.value?.review?.status!=='completed'&&doneCount.value+1===taskList.value.length?'提交并完成':nextIndex.value<0?'提交本条':'提交并下一条')
async function changeFilter(){if(busy.value||recheck.value)return;await action(async()=>{clearTimeout(saveTimer);saveTimer=undefined;await saveReview();const first=filteredTasks.value[0];if(first){position.value=first.index;loadReview();await persistPosition()}})}
async function persistPosition(index=position.value){
 await api('/projects/'+selectedId.value,{method:'PATCH',body:JSON.stringify({position:index})})
 if(current.value)current.value.position=index
}
async function locateTask(id:string){
 const index=taskList.value.findIndex(row=>row.id===id)
 if(index<0)return
 await action(async()=>{
  await persistPosition(index)
  filter.value='all';position.value=index;loadReview()
  await go('workbench')
 })
}
function beforeUnload(e:BeforeUnloadEvent){
 if(saveTimer||pendingSaves||recheck.value||saveState.value==='保存失败，请重试'||(page.value==='config'&&configDirty.value)){
  e.preventDefault();e.returnValue=''
 }
}
watch(fontSize,v=>localStorage.setItem('bioreview-font',String(v)))

const currentProjectStats=computed(()=>projects.value.find(p=>p.id===selectedId.value))
const pendingChecks=computed(()=>checkRows.value.filter(r=>r.issues.length))
const errorTypes=computed<string[]>(()=>current.value?.error_types||defaultErrorTypes)
watch(annotationOpen,open=>{if(open&&!errorTypes.value.includes(annotation.value.type))annotation.value.type=errorTypes.value[0]})
const defaultErrorTypes=['医学事实错误','关键信息遗漏','医学幻觉','临床推理错误','不合理诊疗建议','潜在安全风险','引用错误','证据不一致','过度推断','其他']
const optionalFields=['context','reference_answer','evidence','references','specialty','instructions','rubric','conversation','metadata']
const fieldLabels:Obj={sample_id:'样本编号',question:'医学问题',response:'待评价回答',response_id:'回答编号',context:'病例背景',reference_answer:'参考答案',evidence:'原始证据',references:'参考文献',specialty:'医学专科',instructions:'评审说明',rubric:'病例评分标准',conversation:'多轮对话',metadata:'附加备注'}
const date=(s:string)=>new Date(s).toLocaleDateString(lang.value==='zh'?'zh-CN':'en-US',{month:'short',day:'numeric'})
const percent=(p:Obj)=>p.total?Math.round(p.completed/p.total*100):0
async function refreshProjects(){projects.value=await api('/projects')}
async function openProject(id:string,target='project'){
 if(saveTimer||pendingSaves||saveState.value==='保存失败，请重试'){clearTimeout(saveTimer);saveTimer=undefined;await saveReview(false)}
 await action(async()=>{if(id!==selectedId.value){preview.value=null;importedCount.value=0;importMode.value='table';reportOptions.value={};pairwise.value=false;balanceAB.value=true;randomize.value=false;}filter.value='all';completionOpen.value=false;current.value=await api('/projects/'+id);selectedId.value=id;localStorage.setItem('bioreview-project',id); taskList.value=await api('/projects/'+id+'/tasks');config.value=clone(current.value!.metrics);configDirty.value=false;position.value=Math.min(current.value!.position||0,Math.max(0,taskList.value.length-1));loadReview();await go(target)})
}
function loadReview(){
 loadingReview=true;const r=task.value?.revised_review||task.value?.review;review.value=r?.ratings?clone(r):{ratings:{},notes:'',annotations:[],flag:false,status:'draft'}
 for(const m of current.value?.metrics||[]) if(!review.value.ratings[m.id])review.value.ratings[m.id]={value:null,reason:''}
 translationModes.value={source:'original',answer:'original'};textSearch.value='';opinion.value='';recheck.value=false;recheckError.value='';aiResult.value=null;selectedText.value='';activeAnnotationId.value='';annotationOpen.value=false;saveState.value='';queueMicrotask(()=>loadingReview=false)
}
watch(review,()=>{if(loadingReview||!task.value||!canEditReview.value||recheck.value)return;saveState.value='正在保存…';clearTimeout(saveTimer);saveTimer=setTimeout(()=>{saveTimer=undefined;void saveReview(false).catch((e:Error)=>{error.value=e.message;saveState.value='保存失败，请重试'})},600)},{deep:true})
watch(config,()=>{configDirty.value=JSON.stringify(config.value)!==JSON.stringify(current.value?.metrics||[])},{deep:true})
async function startRecheck(){
 if(busy.value||!task.value||recheck.value)return
 await action(async()=>{
  if(saveTimer||pendingSaves||saveState.value==='保存失败，请重试'){
   clearTimeout(saveTimer)
   saveTimer=undefined
   await saveReview()
  }
  selectedText.value=''
  recheck.value=true
  const previous=task.value.revised_review||task.value.review
  review.value=clone(previous)
  for(const metric of current.value?.metrics||[]){
   review.value.ratings[metric.id]??={value:null,reason:''}
  }
  opinion.value=''
  recheckError.value=''
 })
 if(recheck.value){
  await nextTick()
  recheckOpinionInput.value?.focus()
  recheckOpinionInput.value?.closest('.recheck-banner')?.scrollIntoView({block:'nearest'})
 }
}
function cancelRecheck(){
 loadingReview=true
 review.value=clone(task.value.revised_review||task.value.review)
 for(const metric of current.value?.metrics||[]){
  review.value.ratings[metric.id]??={value:null,reason:''}
 }
 recheck.value=false
 opinion.value='';selectedText.value='';activeAnnotationId.value='';recheckError.value=''
 void nextTick(()=>loadingReview=false)
}
const elapsed=ref(0),sessionSeconds=ref(0),rest=ref(false)
let lastTick=Date.now(),lastActive=lastTick
watch([()=>task.value?.id,recheck],()=>{
 elapsed.value=Number(review.value.seconds||0)
 lastTick=Date.now()
},{immediate:true})
const duration=computed(()=>Math.floor(elapsed.value/60)+':'+String(elapsed.value%60).padStart(2,'0'))
const estimate=computed(()=>{
 const seconds=taskList.value.map(t=>t.revised_review||t.review).filter(r=>r?.status==='completed'&&r.seconds>0).map(r=>r.seconds)
 const n=taskList.value.length-doneCount.value
 return n&&seconds.length?' · 剩余 '+n+' 条，约 '+Math.ceil(n*seconds.reduce((a,b)=>a+b,0)/seconds.length/60)+' 分钟':''
})
const timer=setInterval(()=>{
 const now=Date.now(), gap=now-lastTick
 lastTick=now
 if(now-lastActive>300000){rest.value=false;sessionSeconds.value=0}
 if(gap>3000||document.hidden||page.value!=='workbench'||!canEditReview.value||filteredPosition.value<0||completionOpen.value)return
 lastActive=now
 if(review.value.status!=='completed'||recheck.value)elapsed.value++
 if(++sessionSeconds.value>=2700)rest.value=true
},1000)
onBeforeUnmount(()=>clearInterval(timer))
async function saveReview(submit=false){
 if(!task.value||!current.value||!canEditReview.value||(recheck.value&&!submit))return
 if(!submit&&!saveState.value)return
 const pid=selectedId.value,tid=task.value.id,body=clone(review.value),revision=recheck.value,revisionOpinion=opinion.value
 if(submit)body.status='completed';else if(body.status!=='completed')body.status='draft'
 const unsent=JSON.stringify(body)
 if(!body.flag)body.flag_reason=''
 body.seconds=elapsed.value
 pendingSaves++;saveState.value='正在保存…'
 const request=saveQueue.catch(()=>{}).then(async()=>{
  const result=await api(`/projects/${pid}/tasks/${tid}/${revision?'revision':'review'}`,{method:revision?'POST':'PUT',body:JSON.stringify(revision?{...body,opinion:revisionOpinion}:body)})
  if(result.snapshot_warning)error.value=result.snapshot_warning
  if(selectedId.value===pid){const i=taskList.value.findIndex(t=>t.id===tid);if(i>=0)taskList.value[i]=result
   if(task.value?.id===tid){saveState.value=JSON.stringify(review.value)===unsent||submit?t('saved'):'等待保存…';if(submit){current.value!.locked=true;loadingReview=true;review.value.status='completed';await nextTick();loadingReview=false}}
  }
  await refreshProjects()
 })
 saveQueue=request
 try{await request}catch(e){saveState.value='保存失败，请重试';throw e}finally{pendingSaves--}
}
async function moveTo(i:number){if(busy.value||recheck.value||i<0||i>=taskList.value.length)return;clearTimeout(saveTimer);saveTimer=undefined;await action(async()=>{if(!recheck.value)await saveReview();position.value=i;loadReview();await persistPosition()})}
async function submit(){
 if(busy.value||!task.value||!canEditReview.value||filteredPosition.value<0)return
 if(!current.value?.metrics.length||!wizard.value?.validateAll())return
 if(recheck.value&&!opinion.value.trim()){recheckError.value='请填写复核意见';recheckOpinionInput.value?.focus();return}
 clearTimeout(saveTimer);saveTimer=undefined
 await action(async()=>{
  const oldPosition=position.value
  const wasRevision=recheck.value
  const wasComplete=doneCount.value===taskList.value.length
  await saveReview(true)
  if(wasRevision){
   cancelRecheck()
   if(filteredPosition.value<0)filter.value='all'
   notify('复核评价已保存')
   return
  }
  notify(t('saved'))
  if(!wasComplete&&doneCount.value===taskList.value.length){
   if(filteredPosition.value<0)filter.value='all'
   completionOpen.value=true
   return
  }
  const rows=filteredTasks.value;const next=rows.find(r=>r.index>oldPosition)||rows[0]
  if(next&&next.index!==oldPosition){position.value=next.index;loadReview();await persistPosition()}
 })
}
async function createProject(){await action(async()=>{const p=await api('/projects',{method:'POST',body:JSON.stringify(newForm.value)});modal.value=false;await refreshProjects();await openProject(p.id);newForm.value={name:'',description:'',reviewer_id:'R001',template:'clinical'}})}
async function deleteProject(p:Obj){const confirmed=await ask({title:'移入回收站',message:'项目和评审记录可从首页的「导入与回收站」恢复。请核对并输入项目名。',inputLabel:'项目名称',expected:p.name,confirmLabel:'移入回收站'});if(confirmed===null)return;await action(async()=>{await api('/projects/'+p.id,{method:'DELETE'});if(selectedId.value===p.id){selectedId.value='';current.value=null;taskList.value=[];localStorage.removeItem('bioreview-project')}await refreshProjects()})}
const generating=ref(false)
async function startDemo(kind='starter'){
 await action(async()=>{
  const project=await api('/demo/'+kind,{method:'POST'});modal.value=false
  await refreshProjects()
  await openProject(project.id,'workbench')
  notify('先阅读材料和回答，再用数字键评分，按 Enter 填写理由。')
 })
}
async function generated(f:File,models:string[]){
 await previewFile(f)
 if(preview.value){importMode.value='table';answerFields.value=models;randomize.value=true;pairwise.value=false}
}
function updateStudy(p:Obj,kind:string){
 current.value=p
 if(kind==='wording')config.value=clone(p.metrics)
}
function setImportMode(mode:'table'|'generate'){
 if(generating.value||busy.value)return
 importMode.value=mode
 importErrors.value=[]
}
function scaleRule(m:Obj){
 const requirement=m.required?'必填':'选填'
 if(m.reason_required)return requirement+' · 需理由'
 if(m.low_reason)return requirement+' · 低分或风险需理由'
 return requirement
}
const commonRule=computed(()=>{
 const items=config.value
 if(items.length<2)return ''
 const rule=scaleRule(items[0])
 return items.every(m=>scaleRule(m)===rule)?rule:''
})
function schemeSummary(s:Obj){
 if(s.kind==='level')return s.options.length+' 级'
 if(s.kind==='numeric')return s.min+' – '+s.max+' 分'
 const labels:Obj={binary:'是 / 否',category:'分类',ab:'A/B 偏好',rubric:'多选条目',multi:'多选分类',custom:'自定义选项'}
 return labels[s.kind]||s.kind
}
const extraKeys=['sample_id','response_id',...optionalFields]
const answerCandidates=computed<string[]>(()=>(
 (preview.value?.fields||[]).filter((field:string)=>answerFields.value.includes(field)||
 (field!==mapping.value.question&&!extraKeys.some(k=>mapping.value[k]===field)))
))
watch(()=>mapping.value.question,q=>{answerFields.value=answerFields.value.filter(f=>f!==q)})
const detected=computed(()=>extraKeys.filter(k=>mapping.value[k]).length)
async function uploadFile(e:Event){const f=(e.target as HTMLInputElement).files?.[0];if(f)await previewFile(f)}
async function dropFile(e:DragEvent){dragOver.value=false;const f=e.dataTransfer?.files?.[0];if(f)await previewFile(f)}
async function previewFile(f:File){importErrors.value=[];preview.value=null;importedCount.value=0;seed.value=crypto.randomUUID();await action(async()=>{const fd=new FormData();fd.append('file',f);preview.value=await api('/projects/'+selectedId.value+'/preview',{method:'POST',body:fd});mapping.value=clone(preview.value!.mapping);answerFields.value=preview.value!.mapping.response?[preview.value!.mapping.response]:[];importName.value=f.name;pairwise.value=current.value?.metrics.some((m:Obj)=>m.scheme.kind==='ab')||false;randomize.value=false})}
async function doImport(){importErrors.value=[];await action(async()=>{const r=await api('/projects/'+selectedId.value+'/import',{method:'POST',body:JSON.stringify({token:preview.value!.token,mapping:mapping.value,answers:answerFields.value,pairwise:pairwise.value,generate_ids:!mapping.value.sample_id,randomize:randomize.value,balance_ab:balanceAB.value,seed:seed.value})});preview.value=null;importedCount.value=r.count;await refreshProjects();await openProject(selectedId.value,'import')})}
function downloadErrors(){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(new Blob(['\uFEFF'+importErrors.value.join('\r\n')],{type:'text/plain'}))
 a.download='import-issues.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)
}
async function uploadAttachment(e:Event){const f=(e.target as HTMLInputElement).files?.[0];if(!f)return;await action(async()=>{const fd=new FormData();fd.append('file',f);current.value!.attachments=await api('/projects/'+selectedId.value+'/attachments',{method:'POST',body:fd});notify('附件已保存')})}
function newScheme(kind='level',n=5):Obj{return {kind,name:kind,options:kind==='binary'?[{label:'是',value:'yes'},{label:'否',value:'no'}]:kind==='ab'?[{label:'A 更优',value:'A'},{label:'B 更优',value:'B'},{label:'相当',value:'tie'},{label:'均不合格',value:'neither'}]:kind==='category'?[{label:'正确',value:'correct'},{label:'部分正确',value:'partial'},{label:'错误',value:'wrong'}]:Array.from({length:n},(_,i)=>({label:String(i+1),value:String(i+1),description:'',weight:1})),min:0,max:10,step:1,direction:'higher',allow_na:true,allow_unknown:true}}
function changeScheme(m:Obj){m.scheme=newScheme(m.scheme.kind)}
function useTemplate(){config.value=presets.value.custom_templates[templateChoice.value]?clone(presets.value.custom_templates[templateChoice.value]):clone(presets.value.metrics.filter((m:Obj)=>presets.value.templates[templateChoice.value]?.includes(m.id)))}
function addMetric(){config.value.push({id:'custom_'+Date.now(),name:'自定义指标',name_en:'Custom metric',definition:'',required:true,reason_required:false,low_reason:false,scheme:newScheme()})}
async function saveConfig(start=false){await action(async()=>{current.value=await api('/projects/'+selectedId.value,{method:'PATCH',body:JSON.stringify({metrics:config.value})});configDirty.value=false;loadReview();await refreshProjects();notify(t('saved'));if(start)await go(taskList.value.length?'workbench':'import')})}
async function saveTemplate(){const name=await ask({title:'保存为我的模板',message:'输入名称以保存当前配置。同名模板会更新。',inputLabel:'模板名称',confirmLabel:'保存模板'});if(name?.trim())await action(async()=>{await api('/templates',{method:'POST',body:JSON.stringify({name:name.trim(),metrics:config.value})});presets.value=await api('/presets');notify('模板已保存')})}
function reorder(i:number,delta:number){const j=i+delta;if(j>=0&&j<config.value.length)[config.value[i],config.value[j]]=[config.value[j],config.value[i]]}
function toggleMulti(id:string,value:string){const v=review.value.ratings[id].value;let list=Array.isArray(v)?[...v]:[];list.includes(value)?list=list.filter(x=>x!==value):list.push(value);review.value.ratings[id].value=list}
function htmlText(raw='',searchable=false){let content=DOMPurify.sanitize(marked.parse(raw,{async:false}) as string,{FORBID_TAGS:['img','video','audio','iframe']});if(searchable&&textSearch.value.trim()){const escaped=textSearch.value.trim().replace(/[.*+?^${}()|[\]\\]/g,'\\$&');const doc=new DOMParser().parseFromString(content,'text/html');const walker=doc.createTreeWalker(doc.body,NodeFilter.SHOW_TEXT);const nodes:Text[]=[];while(walker.nextNode())nodes.push(walker.currentNode as Text);for(const node of nodes){const pieces=node.data.split(new RegExp(`(${escaped})`,'gi'));if(pieces.length>1){const frag=doc.createDocumentFragment();pieces.forEach((s,i)=>{if(i%2){const mark=doc.createElement('mark');mark.className='search-hit';mark.textContent=s;frag.append(mark)}else frag.append(document.createTextNode(s))});node.replaceWith(frag)}}content=doc.body.innerHTML}return content}
const hitCount=ref(0),hitPosition=ref(-1)
function answerHits(){
 return Array.from(document.querySelectorAll<HTMLElement>('.answer-pane .search-hit')).filter(hit=>hit.getClientRects().length>0)
}
function syncHits(){
 const hits=answerHits()
 hitCount.value=hits.length
 if(hitPosition.value>=hits.length)hitPosition.value=-1
 hits.forEach((hit,i)=>hit.classList.toggle('current-hit',i===hitPosition.value))
 return hits
}
watch([textSearch,()=>task.value?.id,()=>translationModes.value.answer],()=>{hitPosition.value=-1;syncHits()},{flush:'post'})
watch(()=>review.value.annotations,()=>syncHits(),{deep:true,flush:'post'})
function jumpHit(delta:number){
 const hits=answerHits()
 if(!hits.length)return
 hitPosition.value=hitPosition.value<0?(delta>0?0:hits.length-1):(hitPosition.value+delta+hits.length)%hits.length
 syncHits()
 hits[hitPosition.value].scrollIntoView({block:'nearest',inline:'nearest'})
}
function toggleSearch(){
 searchOpen.value=!searchOpen.value
 if(searchOpen.value)void nextTick(()=>searchInput.value?.focus())
 else textSearch.value=''
}
function searchShortcut(e:KeyboardEvent){
 if(e.isComposing)return
 if(e.key==='Enter'&&!e.ctrlKey&&!e.altKey&&!e.metaKey){e.preventDefault();e.stopPropagation();jumpHit(e.shiftKey?-1:1)}
 if(e.key==='Escape'){e.preventDefault();e.stopPropagation();textSearch.value=''}
}
function answerHtml(raw:string,answer:string){
 const doc=new DOMParser().parseFromString(htmlText(raw,true),'text/html'),walker=doc.createTreeWalker(doc.body,NodeFilter.SHOW_TEXT),nodes:Text[]=[]
 while(walker.nextNode())nodes.push(walker.currentNode as Text)
 let offset=0
 const annotations=(review.value.annotations||[]).filter((a:Obj)=>(a.answer||'A')===answer&&a.start>=0&&a.end>a.start)
 for(const node of nodes){
  const start=offset,end=start+node.data.length;offset=end
  const ranges=annotations.filter((a:Obj)=>a.start<end&&a.end>start)
  if(!ranges.length)continue
  const points=[...new Set<number>([start,end,...ranges.flatMap((a:Obj)=>[Math.max(start,a.start),Math.min(end,a.end)])])].sort((a,b)=>a-b)
  const frag=doc.createDocumentFragment()
  for(let i=0;i<points.length-1;i++){const left=points[i],right=points[i+1],a=ranges.find((r:Obj)=>r.start<=left&&r.end>=right),text=node.data.slice(left-start,right-start)
   if(a){const mark=doc.createElement('mark');mark.className=a.severity==='严重'?'annotation-highlight severe':'annotation-highlight';mark.dataset.annotation=a.id;mark.title=a.type+' · '+a.severity;mark.tabIndex=0;mark.textContent=text;frag.append(mark)}else frag.append(doc.createTextNode(text))}
  node.replaceWith(frag)
 }
 return doc.body.innerHTML
}
function focusAnnotation(id?:string){
 const element=document.getElementById(id?'annotation-'+id:'annotation-list')
 if(!element)return
 element.scrollIntoView({block:'nearest'})
 if(!id)return
 activeAnnotationId.value=id
 clearTimeout(annotationTimer)
 annotationTimer=setTimeout(()=>activeAnnotationId.value='',1500)
}
function locateAnnotation(e:Event){
 const id=(e.target as HTMLElement).closest<HTMLElement>('[data-annotation]')?.dataset.annotation
 if(id)focusAnnotation(id)
}
function captureSelection(){
 if(annotationOpen.value)return
 const selection=window.getSelection()
 const raw=selection?.toString()||''
 const text=raw.trim()
 const anchor=selection?.anchorNode
 const host=anchor?.parentElement?.closest<HTMLElement>('.answer-pane [data-answer]')
 if(!text||!selection?.rangeCount||!host||!selection.focusNode||!host.contains(selection.focusNode)){
  selectedText.value=''
  return
 }
 const range=selection.getRangeAt(0)
 const prefix=range.cloneRange()
 prefix.selectNodeContents(host)
 prefix.setEnd(range.startContainer,range.startOffset)
 selectedText.value=text
 selectionStart.value=prefix.toString().length+raw.indexOf(text)
 selectedAnswer.value=host.dataset.answer==='B'?'B':'A'
}
function addAnnotation(){if(!selectedText.value||!canEditReview.value||busy.value)return;review.value.annotations.push({...clone(annotation.value),text:selectedText.value,start:selectionStart.value,end:selectionStart.value+selectedText.value.length,offset_basis:'rendered_text_content',answer:selectedAnswer.value,id:crypto.randomUUID()});annotationOpen.value=false;selectedText.value='';window.getSelection()?.removeAllRanges();annotation.value={type:'医学事实错误',severity:'一般',reason:'',evidence:''}}
async function refreshChecks(){if(selectedId.value)checkRows.value=await api('/projects/'+selectedId.value+'/checks')}
async function saveSettings(silent=false){await api('/settings',{method:'PUT',body:JSON.stringify(settings.value)});settings.value=await api('/settings');if(!silent)notify(t('settingsSaved'))}
async function testConnection(){
 if(busy.value||connectionPending.value)return
 connectionState.value='saving';connectionMessage.value='正在保存当前配置…';error.value=''
 try{
  await saveSettings(true)
  connectionState.value='testing';connectionMessage.value=`正在连接模型，请稍候（超时设置：${settings.value.timeout} 秒）…`
  await api('/settings/test',{method:'POST'})
  connectionState.value='success';connectionMessage.value='连接成功，模型已返回有效的 JSON 响应。';notify('连接成功')
 }catch(e:any){connectionState.value='error';connectionMessage.value=e.message||'测试连接失败，请检查配置后重试'}
}
function clearConnectionResult(){if(!connectionPending.value){connectionState.value='idle';connectionMessage.value=''}}
async function openManagedProject(id:string){await refreshProjects();await openProject(id)}
async function refreshManager(){
 await refreshProjects()
 if(['research','export','import'].includes(page.value)){
  if(page.value==='import')importedCount.value=0
  await openProject(selectedId.value,page.value)
 }
 if(selectedId.value&&!projects.value.some(p=>p.id===selectedId.value)){selectedId.value='';current.value=null;taskList.value=[];localStorage.removeItem('bioreview-project')}
}
function projectChanged(updated:Obj){
 if(current.value?.id===updated.id)current.value=updated
 const index=projects.value.findIndex(p=>p.id===updated.id)
 if(index>=0)projects.value[index]={...projects.value[index],...updated}
 notify(lang.value==='en'?'Project saved':'项目资料已保存')
}
function providerChanged(){const values:Obj={DeepSeek:['https://api.deepseek.com','deepseek-chat'],OpenAI:['https://api.openai.com/v1','gpt-4o-mini'],'通义千问':['https://dashscope.aliyuncs.com/compatible-mode/v1','qwen-plus'],Ollama:['http://127.0.0.1:11434/v1','qwen2.5']};if(values[settings.value.provider])[settings.value.base_url,settings.value.model]=values[settings.value.provider];settings.value.api_key=''}
async function changeMode(e:Event){
 const control=e.target as HTMLSelectElement
 const mode=control.value
 control.value=current.value!.mode
 if(mode!=='strict'&&await ask({title:'启用 AI 评审模式',message:'请确认研究方案允许使用 AI。调用前仍需在工作台单独授权发送当前材料。',confirmLabel:'确认切换'})===null)return
 await action(async()=>{
  current.value=await api('/projects/'+selectedId.value,{method:'PATCH',body:JSON.stringify({mode})})
  consent.value=false
 })
}
async function runAI(){await action(async()=>{clearTimeout(saveTimer);saveTimer=undefined;await saveReview();aiResult.value=await api(`/projects/${selectedId.value}/tasks/${task.value.id}/ai`,{method:'POST',body:JSON.stringify({operation:current.value!.mode==='independent'?'independent':aiOp.value,consent:consent.value})});taskList.value=await api('/projects/'+selectedId.value+'/tasks');notify('AI结果已独立保存')})}
function focusSubmit(){void nextTick(()=>document.querySelector<HTMLButtonElement>('.rating-footer .primary')?.focus())}
function shortcuts(e:KeyboardEvent){
 if(e.defaultPrevented||e.isComposing||page.value!=='workbench')return
 const target=e.target as HTMLElement
 if(target.closest('.modal-backdrop,.hp-editor'))return
 if(e.key==='Escape'){
  if(completionOpen.value){completionOpen.value=false;return}
  if(workbenchExpanded.value){e.preventDefault();workbenchExpanded.value=false}
  return
 }
 if(e.ctrlKey&&e.key==='Enter'&&canEditReview.value){
  e.preventDefault();void submit();return
 }
 if(target.matches('input,textarea,select,[contenteditable]'))return
 if(e.altKey&&e.key==='ArrowRight'){e.preventDefault();void moveTo(nextIndex.value)}
 if(e.altKey&&e.key==='ArrowLeft'){e.preventDefault();void moveTo(previousIndex.value)}
}
watch(()=>route.query.project,async id=>{if(id&&String(id)!==selectedId.value){await openProject(String(id),page.value);if(page.value==='checks'||page.value==='export')await action(refreshChecks)}})
watch(lang,()=>{localStorage.setItem('bioreview-language',lang.value);document.documentElement.lang=lang.value==='zh'?'zh-CN':'en'})
watch(page,async(v,old)=>{if(old==='workbench')toast.value='';if(v!=='workbench'){workbenchExpanded.value=false;completionOpen.value=false;searchOpen.value=false;}error.value='';if(old==='workbench'&&saveTimer){clearTimeout(saveTimer);saveTimer=undefined;await action(()=>saveReview())}if(v==='checks'||v==='export')await action(refreshChecks);if(v==='settings'&&!reviewerOnly.value)await action(async()=>settings.value=await api('/settings'))})
const removeRouteGuard=router.beforeEach(async(to,from)=>{
 if(to.fullPath===from.fullPath)return
 if(generating.value&&page.value==='import'){
  const leave=await ask({title:'停止生成并离开？',message:'离开后将丢失当前生成进度，已发出的请求可能仍会计费。',confirmLabel:'停止并离开'})
  if(leave===null)return false
 }
 if(page.value==='config'&&configDirty.value){
  const decision=await ask({title:'评审配置尚未保存',message:'离开后，未保存的修改将丢失。',confirmLabel:'放弃修改'})
  if(decision===null)return false
  config.value=clone(current.value?.metrics||[])
  configDirty.value=false
 }
 if(recheck.value){
  const decision=await ask({title:'复核尚未保存',message:'离开后，本轮未提交的复核将丢失。',confirmLabel:'放弃复核'})
  if(decision===null)return false
  cancelRecheck()
 }
 if(saveTimer||pendingSaves||saveState.value==='保存失败，请重试'){
  clearTimeout(saveTimer);saveTimer=undefined
  try{await saveReview()}catch(e:any){error.value=e.message;return false}
 }
})
onMounted(async()=>{loading.value=true;await action(async()=>{build.value=await api('/version');reviewerOnly.value=build.value.reviewer;await refreshProjects();presets.value=await api('/presets');if(selectedId.value&&projects.value.some(p=>p.id===selectedId.value)){current.value=await api('/projects/'+selectedId.value);taskList.value=await api('/projects/'+selectedId.value+'/tasks');config.value=clone(current.value!.metrics);position.value=Math.min(current.value!.position||0,Math.max(0,taskList.value.length-1));loadReview()}else selectedId.value='';if(!['projects','library','settings'].includes(page.value)&&!current.value)await go('projects');if(page.value==='checks'||page.value==='export')await refreshChecks();if(page.value==='settings'&&!reviewerOnly.value)settings.value=await api('/settings')});loading.value=false;window.addEventListener('keydown',shortcuts);window.addEventListener('beforeunload',beforeUnload);document.addEventListener('selectionchange',captureSelection)})
onBeforeUnmount(()=>{window.removeEventListener('keydown',shortcuts);window.removeEventListener('beforeunload',beforeUnload);removeRouteGuard();clearTimeout(saveTimer);clearTimeout(annotationTimer);document.removeEventListener('selectionchange',captureSelection);closeDialog()})
</script>

<template>
 <div :class="['app-shell',{'homepage-route':page==='projects'}]">

  <div class="main-shell">
   <div v-if="error" class="error-banner" role="alert"><CircleHelp :size="18"/><span>{{error}}</span><button class="icon-button" aria-label="关闭错误" @click="error=''"><X :size="16"/></button></div>
   <HomeDashboard :reviewer-only="reviewerOnly" :class="{'workbench-expanded':page==='workbench'&&workbenchExpanded}" :view="page" :function-label="reviewerOnly&&page==='settings'?'软件更新':t(page)"  :projects="projects" :current="current" :busy="busy" :language="lang" @open="openProject" @new="modal=true" @demo="startDemo" @navigate="go" @back="go(['library','settings'].includes(page)?'projects':current?'project':'projects')" @home="go('projects')" @delete="deleteProject" @refresh="action(refreshProjects)" @language="lang=lang==='zh'?'en':'zh'" @error="error=$event" @bookmarks-change="(pid:string,links:Obj[])=>{if(current?.id===pid)current.bookmarks=links}">
   <template #default="{workspaceDark,setTheme,manageBookmarks}">
   <div v-if="loading" class="loading-state"><LoaderCircle class="spin"/>{{t('loading')}}</div>
   <main v-else :class="['content','feature-content',{'workbench-content':page==='workbench'}]">
    <template v-if="page==='library'">
     <div class="page-heading"><h1>{{t('library')}}</h1></div>
     <ProjectLibrary :ask="ask" :reviewer-only="reviewerOnly" @refresh="refreshManager" @open="openManagedProject"/>
    </template>
    <template v-else-if="page==='settings'">
     <section class="page-heading"><h1>{{reviewerOnly?'软件更新':t('settings')}}</h1></section>
     <SoftwareUpdate v-if="build.portable" :build="build" :ask="ask"/>
     <section v-if="!reviewerOnly" class="form-panel narrow"><h2>模型 API</h2><fieldset :disabled="connectionPending" @input="clearConnectionResult" @change="clearConnectionResult"><div class="form-grid"><label>{{lang==='en'?'Provider':'服务商'}}<select v-model="settings.provider" @change="providerChanged"><option v-for="p in ['DeepSeek','通义千问','OpenAI','Ollama','Custom']">{{p}}</option></select></label><label>{{lang==='en'?'Model name':'模型名称'}}<input v-model="settings.model"/></label><label class="span2">Base URL<input v-model="settings.base_url" placeholder="https://example.com/v1"/><small>填写至 /v1（如服务商要求），不包含 /chat/completions。</small></label><label class="span2">API Key<input v-model="settings.api_key" type="password" autocomplete="new-password" :placeholder="settings.has_key?'留空沿用已保存的密钥':'输入 API Key'"/></label></div>
      <details class="flow-details"><summary>{{lang==='en'?'Advanced settings':'高级参数'}}</summary>
       <div class="form-grid"><label>{{lang==='en'?'Timeout (s)':'超时时间（秒）'}}<input v-model.number="settings.timeout" type="number" min="1" max="300"/></label><label>{{lang==='en'?'Temperature':'采样温度'}}<input v-model.number="settings.temperature" type="number" min="0" max="2" step="0.1"/></label></div>
      </details></fieldset><div class="button-row"><button class="primary" :disabled="busy||connectionPending" @click="clearConnectionResult();action(()=>saveSettings())">{{t('save')}}</button><button class="secondary" :disabled="busy||connectionPending" @click="testConnection"><LoaderCircle v-if="connectionPending" class="spin" :size="16"/>{{connectionPending?'测试中…':'测试连接'}}</button></div><div v-if="connectionMessage" :class="['api-connection-result',{failed:connectionState==='error'}]" :role="connectionState==='error'?'alert':'status'"><CircleHelp v-if="connectionState==='error'" :size="17"/><CheckCircle2 v-else-if="connectionState==='success'" :size="17"/><LoaderCircle v-else class="spin" :size="17"/><span>{{connectionMessage}}</span></div></section>
    </template>
    <div v-else-if="!current" class="empty-state"><FolderOpen :size="38"/><h2>{{t('noProject')}}</h2><button class="primary" @click="go('projects')">{{t('projects')}}<ArrowRight :size="16"/></button></div>
    <template v-else>
     <div v-if="!['workbench','checklist'].includes(page)" class="page-heading"><h1>{{page==='research' && current.assignment?'回传评分':t(page)}}</h1></div>
     <ProjectSettings v-if="page==='project-settings'" :key="selectedId" :project="current" :tasks="taskList" :ask="ask" :api="api" @updated="projectChanged" @open="openManagedProject"/>
     <TeamReview v-if="page==='research'" :key="selectedId" :project="current" :tasks="taskList" :ask="ask" @refresh="refreshManager" @navigate="go"/>
     <ReportCenter v-if="page==='export'&&!reviewerOnly" :key="selectedId" :project="current" :tasks="taskList" :ask="ask" :initial="reportOptions" :pending="pendingChecks.length" @refresh="refreshManager" @navigate="go"/>


     <template v-if="page==='import'&&!current.assignment">
      <div v-if="importedCount&&!current.locked" class="notice import-success" role="status">
       <CheckCircle2 :size="18"/>本次新增 {{importedCount}} 条任务
       <button class="primary" :disabled="busy" @click="go('config')">下一步 · 确认评审量表</button>
       <button class="secondary" :disabled="busy" @click="go('workbench')">直接开始盲评</button>
      </div>
      <template v-if="!current.locked">
       <div class="import-actions">
        <nav class="flow-switch" aria-label="材料来源">
         <button :disabled="generating||busy" :aria-pressed="importMode==='table'" @click="setImportMode('table')">上传已有问答表</button>
         <button :disabled="generating||busy" :aria-pressed="importMode==='generate'" @click="setImportMode('generate')">只有题库 · 生成回答</button>
        </nav>
        <div v-if="importMode==='table'" class="button-row"><a class="text-button" href="/api/import-template/xlsx" download>Excel 模板</a><a class="text-button" href="/api/import-template/csv" download>CSV 模板</a></div>
       </div>
       <label class="upload-zone" :class="{dragging:dragOver,compact:preview||importedCount}" @dragover.prevent="dragOver=true" @dragleave.prevent="dragOver=false" @drop.prevent="!generating&&!busy&&dropFile($event)">
        <Upload :size="24"/><strong>{{preview?'重新选择文件':importMode==='table'?'选择或拖入问答表':'选择或拖入题库'}}</strong>
        <span v-if="!preview">Excel、CSV、JSON、JSONL 或 Markdown · 最大 20 MB</span>
        <input type="file" accept=".xlsx,.csv,.json,.jsonl,.md" @change="uploadFile" @click="($event.target as HTMLInputElement).value=''" :disabled="busy||generating"/>
       </label>
       <div v-if="preview" class="form-panel import-panel">
        <div class="section-heading"><h2>{{importName}}</h2><span>{{preview.count}} 行</span></div>
        <div class="import-main">
         <label>医学问题列 *<select v-model="mapping.question" :disabled="generating"><option value="">选择问题列</option><option v-for="f in preview.fields" :value="f">{{f}}</option></select></label>
         <label v-if="importMode==='table'">评审方式<select v-model="pairwise"><option :value="false">单回答评分</option><option :value="true">A/B 比较</option></select></label>
        </div>
        <template v-if="importMode==='table'">
         <h3>待评价回答列 * <small v-if="pairwise">选择 2–8 列，两两比较</small></h3>
         <div class="checkbox-row answer-fields"><label v-for="f in answerCandidates" :key="f"><input type="checkbox" :value="f" v-model="answerFields"/>{{f}}</label></div>
         <p v-if="!answerCandidates.length" class="muted">没有可用的回答列。可在辅助字段中取消对应映射，或切换到题库生成回答。</p>
         <details class="flow-details"><summary>可选辅助字段<span v-if="detected"> · 已识别 {{detected}} 项</span><span v-if="!mapping.sample_id"> · 自动生成样本编号</span></summary>
          <div class="mapping-grid"><label v-for="key in extraKeys" :key="key">{{fieldLabels[key]}}<select v-model="mapping[key]"><option value="">{{key==='sample_id'?'自动生成':'忽略'}}</option><option v-for="f in preview.fields" :value="f">{{f}}</option></select></label></div>
         </details>
         <div class="checkbox-row"><label v-if="pairwise"><input v-model="balanceAB" type="checkbox"/>平衡 A/B 左右位置</label><label><input v-model="randomize" type="checkbox"/>随机排列任务和回答</label></div>
        </template>
        <ImportTools :key="preview.token" :generate-mode="importMode==='generate'" :pid="selectedId" :preview="preview" :field="mapping.question" :api="api" @running="generating=$event" @clean="preview=$event;importName='redacted.json'" @generated="generated"/>
        <details class="flow-details"><summary>预览前 {{Math.min(5,preview.count)}} 行</summary>
         <div class="table-scroll"><table><thead><tr><th v-for="f in preview.fields">{{f}}</th></tr></thead><tbody><tr v-for="r in preview.rows"><td v-for="f in preview.fields">{{r[f]}}</td></tr></tbody></table></div>
        </details>
        <template v-if="importMode==='table'">
         <div v-if="importErrors.length" class="notice warning"><div><strong>导入未完成 · {{importErrors.length}} 处问题</strong><ol style="max-height:180px;overflow:auto"><li v-for="problem in importErrors">{{problem}}</li></ol><button class="secondary" @click="downloadErrors">下载问题清单</button></div></div>
         <button class="primary" :disabled="busy||generating||!mapping.question||!answerFields.length||answerFields.includes(mapping.question)||(pairwise&&(answerFields.length<2||answerFields.length>8))" @click="doImport">{{t('importSubmit')}}<ArrowRight :size="16"/></button>
        </template>
       </div>
      </template>
      <MaterialHistory v-if="taskList.length" :key="selectedId" :project="current" :tasks="taskList" :ask="ask" @locate="locateTask" @refresh="refreshManager"/>
      <details v-if="current.attachments?.length||(!current.assignment&&!current.revealed_at)" class="flow-details"><summary>参考附件<span v-if="current.attachments?.length"> · {{current.attachments.length}}</span></summary><p v-if="!current.assignment&&!current.revealed_at" class="muted">上传前请移除身份信息，附件不会自动脱敏。</p><label v-if="!current.assignment&&!current.revealed_at" class="file-button secondary"><Plus :size="16"/>添加附件<input type="file" accept=".pdf,.docx,.md,.jpg,.jpeg,.png,.webp" @change="uploadAttachment"/></label><div v-for="a in current.attachments" class="attachment-row"><FileText :size="17"/><a :href="`/api/projects/${selectedId}/attachments/${a.file}`" target="_blank" rel="noopener">{{a.name}}</a></div></details>
     </template>

     <template v-if="page==='config'">
<fieldset :disabled="current.locked" class="config-fieldset">
       <div class="section-heading scale-heading"><h2>当前量表 · {{config.length}} 项</h2>
        <button v-if="!current.locked&&configDirty" class="secondary" :disabled="busy" @click="saveConfig()">保存修改</button></div>
       <details v-if="!current.locked" class="flow-details"><summary>模板与指标库</summary>
       <div class="config-toolbar"><label>{{t('template')}}<select v-model="templateChoice"><option value="clinical">临床医学问答</option><option value="evidence">医学文献与证据评价</option><option value="advice">临床诊疗建议</option><option v-for="(_,n) in presets.custom_templates" :value="n">{{n}}</option></select></label><button class="secondary" @click="useTemplate">应用模板</button><button class="text-button" @click="saveTemplate">保存为我的模板</button></div>
      <div class="metric-library"><strong>内置指标库</strong><button v-for="m in presets.metrics" :class="{chosen:config.some(c=>c.id===m.id)}" @click="config.some(c=>c.id===m.id)?config=config.filter(c=>c.id!==m.id):config.push(clone(m))"><Check v-if="config.some(c=>c.id===m.id)" :size="12"/><Plus v-else :size="12"/>{{m.name}}</button></div>
       </details>
       <p v-if="commonRule" class="scale-rule">全部指标{{commonRule}}</p>
       <div class="scale-list" :class="{'scale-uniform':commonRule}">
      <details v-for="(m,i) in config" :key="m.id" class="scale-item">
        <summary><span class="scale-number">{{String(i+1).padStart(2,'0')}}</span><strong>{{m.name||'未命名指标'}}</strong>
         <span>{{schemeSummary(m.scheme)}}</span>
         <span v-if="!commonRule" class="scale-rule-detail">{{scaleRule(m)}}</span>
         <ChevronDown class="scale-toggle" :size="16" aria-hidden="true"/></summary>
        <div class="metric-editor"><div class="metric-title-row"><span class="metric-index">{{String(i+1).padStart(2,'0')}}</span><input v-model="m.name" :aria-label="'指标名称 '+(i+1)"/><span class="metric-en">{{m.name_en}}</span><button class="icon-button" aria-label="上移指标" :disabled="i===0" @click="reorder(i,-1)"><ArrowUp :size="15"/></button><button class="icon-button" aria-label="下移指标" :disabled="i===config.length-1" @click="reorder(i,1)"><ArrowDown :size="15"/></button><button class="icon-button danger-text" aria-label="删除指标" @click="config.splice(i,1)"><Trash2 :size="16"/></button></div><label class="definition-input">定义<textarea v-model="m.definition" rows="2"/></label><div class="form-grid"><label>评分类型<select v-model="m.scheme.kind" @change="changeScheme(m)"><option value="level">等级评分（3 / 4 / 5 / 7 级）</option><option value="binary">是 / 否判断</option><option value="category">多类别判断</option><option value="numeric">数值评分</option><option value="ab">A/B 偏好</option><option value="rubric">条目式 Rubric（多选满足项）</option><option value="multi">多选错误分类</option><option value="custom">自定义选项</option></select></label><label>分数方向<select v-model="m.scheme.direction"><option value="higher">越高越好</option><option value="lower">越低越好</option><option value="neutral">类别无方向</option></select></label></div><div v-if="m.scheme.kind==='level'" class="button-row"><span>快捷设置：</span><button v-for="n in [3,4,5,7]" class="secondary" @click="m.scheme=newScheme('level',n)">{{n}} 级</button></div><div v-if="m.scheme.kind==='numeric'" class="form-grid three"><label>最小值<input v-model.number="m.scheme.min" type="number"/></label><label>最大值<input v-model.number="m.scheme.max" type="number"/></label><label>步长<input v-model.number="m.scheme.step" type="number" min="0.001" step="any"/></label></div><details v-else class="scheme-options"><summary>评分选项与权重 · {{m.scheme.options.length}} 项</summary><div v-for="(o,j) in m.scheme.options" class="option-editor"><input v-model="o.label" aria-label="选项显示名称" placeholder="显示名称"/><input v-model="o.value" aria-label="选项实际值" placeholder="实际值"/><input v-model="o.description" aria-label="选项含义" placeholder="详细含义"/><input v-if="m.scheme.kind==='rubric'" v-model.number="o.weight" type="number" aria-label="条目权重" placeholder="权重"/><label><input v-model="o.reason_required" type="checkbox"/>必填理由</label><button class="icon-button" aria-label="删除选项" @click="m.scheme.options.splice(j,1)"><X :size="14"/></button></div><button class="text-button" @click="m.scheme.options.push({label:'新选项',value:'option_'+Date.now(),description:'',weight:1})"><Plus :size="14"/>添加选项</button></details><div class="checkbox-row"><label><input v-model="m.required" type="checkbox"/>必填</label><label><input v-model="m.reason_required" type="checkbox"/>总是填写理由</label><label><input v-model="m.low_reason" type="checkbox"/>低分 / 风险判断需理由</label><label><input v-model="m.scheme.allow_na" type="checkbox"/>允许不适用</label><label><input v-model="m.scheme.allow_unknown" type="checkbox"/>允许无法判断</label></div></div></details>
       </div>
       <button v-if="!current.locked" class="add-metric" @click="addMetric"><Plus :size="18"/>添加自定义指标</button>
      </fieldset>
      <details class="form-panel flow-details"><summary>评价模式 · {{current.mode==='strict'?'严格独立盲评':current.mode==='assisted'?'AI 辅助评审':'人机独立评价'}}</summary><label>项目评价模式<select :disabled="!!current.assignment||!!current.revealed_at" :value="current.mode" @change="changeMode"><option value="strict">严格独立盲评（默认，不发送材料）</option><option value="assisted">AI 辅助评审（需研究方案允许）</option><option value="independent">人机独立评价（医生提交后锁定原始评分）</option></select></label><p v-if="current.mode!=='strict'" class="muted" style="margin-top:12px;margin-bottom:0">结果独立保存，不覆盖人工评分。</p></details>
      <details class="form-panel flow-details"><summary>项目阅读与标注</summary>
       <StudyOptions :key="current.id" :project="current" :api="api" :defaults="defaultErrorTypes" @update="updateStudy"/>
      </details>
      <div class="config-save-bar">
       <span>{{configDirty?'有未保存的修改':current.locked?'已锁定评分规则':''}}</span>
       <button class="primary" v-if="!taskList.length" :disabled="busy" @click="configDirty?saveConfig(true):go('import')">{{configDirty?'保存并导入材料':'前往导入材料'}}</button>
       <button class="primary" v-else :disabled="busy" @click="current.locked?go('workbench'):saveConfig(true)">{{current.locked?'进入工作台':'确认量表并开始盲评'}}<ArrowRight :size="16"/></button>
      </div>
     </template>

     <template v-if="page==='workbench'">
      <div v-if="!task||filteredPosition<0" class="empty-state"><BookOpen :size="38"/><h2>{{taskList.length?'该筛选下暂无任务':'尚未导入材料'}}</h2><button v-if="taskList.length" class="primary" @click="filter='all';changeFilter()">查看全部任务</button><button v-else class="primary" @click="go('import')">前往导入材料</button></div>
      <template v-else><div class="task-toolbar"><div class="task-position"><button class="icon-button" :disabled="previousIndex<0||busy||recheck" :title="t('back')" @click="moveTo(previousIndex)"><ChevronLeft :size="18"/></button><select :value="position" :disabled="busy||recheck" aria-label="当前任务" @change="moveTo(Number(($event.target as HTMLSelectElement).value))"><option v-for="item in filteredTasks" :value="item.index">{{item.sample_id}} / {{item.response_id}}</option></select><button class="icon-button" :disabled="nextIndex<0||busy||recheck" :title="t('next')" @click="moveTo(nextIndex)"><ChevronRight :size="18"/></button><span>{{filteredPosition+1}} / {{filteredTasks.length}}</span></div><select v-model="filter" :disabled="busy||recheck" aria-label="任务筛选" @change="changeFilter"><option value="all">全部任务</option><option value="unreviewed">{{t('unreviewed')}}</option><option value="completed">{{t('completed')}}</option><option value="flagged">{{t('pending')}}</option></select><span class="grow"></span><label class="compact-check"><input v-model="review.flag" type="checkbox" :disabled="busy||!canEditReview"/><Flag :size="14"/>{{t('flag')}}</label><button class="text-button workbench-expand-button" :aria-pressed="workbenchExpanded" :aria-label="workbenchExpanded?'退出全屏':'全屏工作台'" :title="workbenchExpanded?'退出全屏（Esc）':'工作台铺满浏览器窗口'" @click="workbenchExpanded=!workbenchExpanded"><Minimize2 v-if="workbenchExpanded" :size="17"/><Maximize2 v-else :size="17"/><span>{{workbenchExpanded?'退出全屏':'全屏'}}</span></button><div v-if="workbenchExpanded" class="fullscreen-controls">
       <button class="icon-button" aria-label="管理书签" title="管理书签" @click="manageBookmarks()"><BookOpen :size="17"/></button>
       <button class="icon-button" :aria-label="workspaceDark?'切换明亮工作区':'切换暗色工作区'" :title="workspaceDark?'切换明亮工作区':'切换暗色工作区'" @click="setTheme(workspaceDark?'light':'dark')"><Sun v-if="workspaceDark" :size="17"/><Moon v-else :size="17"/></button>
      </div><button class="icon-button" aria-label="评分标准" title="评分标准" @click="standardsOpen=true"><CircleHelp :size="18"/></button></div>
      <div class="review-columns" :class="{'source-hidden':sourceHidden}">
       <section v-show="!sourceHidden" class="reading-pane source-pane"><div class="pane-header"><span><FileText :size="16"/>{{t('read')}}</span><span v-if="task.specialty" class="muted">{{task.specialty}}</span></div><TranslationToolbar v-if="!reviewerOnly" :glossary="current.glossary" :project-id="selectedId" :task-id="task.id" scope="source" :text="sourceText" :record="task.translations?.source" :mode="translationModes.source" @mode="translationModes.source=$event" @translated="translated"/><div class="pane-scroll" :style="{fontSize:fontSize+'px'}"><div class="material-block"><h3>{{t('question')}}</h3><div v-show="translationModes.source!=='chinese'" class="markdown question-text" v-html="htmlText(task.question)"></div><div v-if="translationModes.source!=='original'&&translatedText('source','question')" class="reading-translation"><span class="translation-caption">中文译文</span><div class="markdown question-text" v-html="htmlText(translatedText('source','question'))"></div></div></div><details v-for="key in ['context','reference_answer','evidence','references','instructions','rubric','conversation']" v-show="task[key]" :key="task.id+key" class="material-block source-detail" :open="key!=='reference_answer'"><summary>{{key==='reference_answer'?'查看参考答案':fieldLabels[key]}}</summary><Conversation v-if="key==='conversation'&&task[key]" v-show="translationModes.source!=='chinese'" :text="task[key]"/><div v-else v-show="translationModes.source!=='chinese'" class="markdown" v-html="htmlText(task[key])"></div><div v-if="translationModes.source!=='original'&&translatedText('source',key)" class="reading-translation"><span class="translation-caption">中文译文</span><div class="markdown" v-html="htmlText(translatedText('source',key))"></div></div></details><div v-if="current.attachments.length" class="material-block"><h3>附加材料</h3><template v-for="img in current.attachments"><img v-if="/[.](png|jpe?g|webp)$/i.test(img.file)" :src="'/api/projects/'+selectedId+'/attachments/'+img.file" :alt="img.name" loading="lazy" style="width:100%;height:auto;border-radius:6px"/></template><a v-for="a in current.attachments" class="attachment-row"  :href="`/api/projects/${selectedId}/attachments/${a.file}`" target="_blank" rel="noopener"><FileText :size="14"/>{{a.name}}</a></div></div></section>
       <section class="reading-pane answer-pane">
        <div class="pane-header">
         <span><BookOpen :size="16"/>{{t('response')}} {{task.response_b?'A / B':task.response_id||'R01'}}</span>
         <div class="font-tools">
          <button class="icon-button" :aria-label="sourceHidden?'展开材料栏':'折叠材料栏'" :title="sourceHidden?'展开材料栏':'折叠材料栏'" :aria-pressed="sourceHidden" @click="sourceHidden=!sourceHidden"><PanelLeftOpen v-if="sourceHidden" :size="16"/><PanelLeftClose v-else :size="16"/></button>
          <button v-if="task.response_b" class="icon-button compare-toggle" aria-label="并排对比回答" title="并排对比回答" :aria-pressed="compareAnswers" @click="compareAnswers=!compareAnswers"><Columns2 :size="16"/></button>
          <button class="icon-button" aria-label="搜索回答" title="搜索回答" :aria-expanded="searchOpen" @click="toggleSearch"><Search :size="16"/></button>
          <button aria-label="缩小字体" @click="fontSize=Math.max(12,fontSize-1)">A−</button>
          <button aria-label="放大字体" @click="fontSize=Math.min(24,fontSize+1)">A+</button>
         </div>
        </div>
        <TranslationToolbar v-if="!reviewerOnly" :glossary="current.glossary" :project-id="selectedId" :task-id="task.id" scope="answer" :text="answerText" :record="task.translations?.answer" :mode="translationModes.answer" @mode="translationModes.answer=$event" @translated="translated"/>
        <div v-if="searchOpen" class="answer-search" role="search" aria-label="回答内搜索">
         <input ref="searchInput" v-model="textSearch" aria-label="搜索回答中的文本" placeholder="搜索回答中的文本…" @keydown="searchShortcut"/>
         <span v-if="textSearch.trim()" role="status">{{hitPosition+1}} / {{hitCount}}</span>
         <button :disabled="!hitCount" aria-label="上一处匹配" title="上一处匹配（Shift + Enter）" @click="jumpHit(-1)"><ChevronLeft :size="15"/></button>
         <button :disabled="!hitCount" aria-label="下一处匹配" title="下一处匹配（Enter）" @click="jumpHit(1)"><ChevronRight :size="15"/></button>
         <button aria-label="关闭搜索" title="关闭搜索" @click="toggleSearch"><X :size="15"/></button>
        </div>
        <div class="pane-scroll" :style="{fontSize:fontSize+'px'}" @mouseup="captureSelection" @click="locateAnnotation" @keydown.enter="locateAnnotation">
         <div class="answer-body" :class="{'answer-compare':task.response_b&&compareAnswers}">
          <div v-for="item in (task.response_b?[{id:'A',field:'response'},{id:'B',field:'response_b'}]:[{id:'A',field:'response'}])" :key="item.id" class="answer-section">
           <div v-if="task.response_b" class="answer-label">匿名回答 {{item.id}}</div>
           <div v-show="translationModes.answer!=='chinese'" class="markdown answer-text" :data-answer="item.id" v-html="answerHtml(task[item.field],item.id)"></div>
           <div v-if="translationModes.answer!=='original'&&translatedText('answer',item.field)" class="reading-translation">
            <span class="translation-caption">中文译文</span><div class="markdown answer-text" v-html="htmlText(translatedText('answer',item.field),true)"></div>
           </div>
          </div>
         </div>
         <div v-if="review.annotations.length" id="annotation-list" class="annotations">
          <h3>错误标注 · {{review.annotations.length}}</h3>
          <div v-for="(a,i) in review.annotations" :id="'annotation-'+a.id" :key="a.id" class="annotation-item" :class="{'annotation-active':activeAnnotationId===a.id,severe:a.severity==='严重'}">
           <span v-if="task.response_b" class="badge">回答 {{a.answer||'A'}}</span><span class="badge">{{a.type}} · {{a.severity}}</span>
           <blockquote>{{a.text}}</blockquote><p>{{a.reason}}</p><small>{{a.evidence}}</small>
           <button v-if="canEditReview" class="text-button danger-text" :disabled="busy" @click="review.annotations.splice(i,1)">移除</button>
          </div>
         </div>
        </div>
        <div v-if="canEditReview||review.annotations.length" class="pane-footer annotation-footer">
         <button v-if="selectedText&&canEditReview" class="primary" :disabled="busy" @mousedown.prevent @click="annotationOpen=true"><Highlighter :size="14"/>标注所选文本</button>
         <span v-else-if="canEditReview&&!review.annotations.length"><Highlighter :size="14"/>选中文字添加标注</span>
         <button v-if="review.annotations.length" class="text-button" @click="focusAnnotation()">{{review.annotations.length}} 条标注<ChevronDown :size="14"/></button>
        </div>
       </section>
       <section class="reading-pane rating-pane"><div class="pane-header"><span><SlidersHorizontal :size="16"/>{{t('rating')}}</span><span class="badge" role="status">{{saveState||(review.status==='completed'?t('doneStatus'):t('draftStatus'))}}</span></div><div class="pane-scroll"><label v-if="review.flag" style="display:block;margin-bottom:14px">待复核原因<textarea v-model="review.flag_reason" :disabled="!canEditReview||busy" rows="2" maxlength="1000" placeholder="记录需要复查的疑点"/></label><div v-if="recheck" class="recheck-banner">
        <h3>正在编辑复核评价</h3>
        <label for="recheck-opinion">{{t('opinion')}} <strong class="required">必填</strong></label>
        <textarea id="recheck-opinion" ref="recheckOpinionInput" v-model="opinion" :disabled="busy" :aria-invalid="!!recheckError" aria-required="true" rows="2" @input="recheckError=''"></textarea>
        <p v-if="recheckError" class="metric-step-error" role="alert">{{recheckError}}</p>
       </div><div v-else-if="task.frozen" class="notice">{{current.reference_only&&!current.revealed_at?'参考评分已冻结，仅供质量检查。':'项目已揭盲，评分只读。'}}</div><div v-else-if="task.revised_review" class="notice">当前为最新复核评价。</div><div v-else-if="task.human_locked" class="notice">原始评分已锁定。</div><div v-if="!current.metrics.length" class="notice warning">请先配置评价指标。</div><MetricWizard ref="wizard" v-model="review.ratings" :metrics="current.metrics" :task-key="task.id" :disabled="!canEditReview" :busy="busy" :language="lang" @complete="focusSubmit"/><details v-if="canEditReview||review.notes" class="wizard-notes"><summary>{{t('notes')}}</summary><textarea v-model="review.notes" :disabled="!canEditReview" rows="3" placeholder="补充说明（选填）"></textarea></details>
       <div v-if="task.review?.status==='completed'" class="review-revision"><button v-if="!recheck&&!task.frozen" class="secondary" :disabled="busy" @click="startRecheck">建立复核评价</button><details v-if="task.revised_review"><summary>查看原始评价</summary><ReviewRecord :data="task.review" :metrics="current.metrics"/></details><details v-if="task.revisions?.length"><summary>历史与复核 · {{task.revisions.length}}</summary><details v-for="(r,i) in task.revisions" :key="i"><summary>{{new Date(r.at).toLocaleString()}} · {{r.kind==='recheck'?'复核':'历史评价'}}</summary><p v-if="r.review?.opinion">复核意见：{{r.review.opinion}}</p><ReviewRecord :data="r.review" :metrics="current.metrics" :human="i?task.revisions[Number(i)-1].review.ratings:undefined"/></details></details></div>
       <div v-if="current.mode!=='strict'&&!task.frozen" class="ai-section"><h3><Sparkles :size="16"/>{{current.mode==='independent'?'AI 独立评价':'AI 辅助'}}</h3><select v-if="current.mode==='assisted'" v-model="aiOp"><option value="evidence">基于提供证据核查</option><option value="explain">解释医学文本</option><option value="polish">整理医生理由</option><option value="extract">提取建议评价规则</option></select><label class="compact-check"><input v-model="consent" type="checkbox"/>确认方案允许，并授权向已配置接口发送当前材料</label><button class="secondary" :disabled="busy||!consent||recheck" @click="runAI"><Sparkles :size="14"/>运行{{current.mode==='independent'?'并锁定原始医生评分':''}}</button><ReviewRecord v-if="aiResult" :comparison="aiResult.operation==='independent'?'AI':undefined" :data="aiResult.result" :metrics="current.metrics" :human="task.review?.ratings"/><details v-if="task.ai_records.length"><summary>AI 记录 · {{task.ai_records.length}}</summary><details v-for="(r,i) in task.ai_records" :key="i"><summary>{{new Date(r.at).toLocaleString()}} · {{r.operation==='independent'?'独立评价':r.operation==='translation'?'离线翻译':'辅助分析'}}</summary><ReviewRecord :comparison="r.operation==='independent'?'AI':undefined" :data="r.result" :metrics="current.metrics" :human="r.operation==='independent'?task.review?.ratings:undefined"/></details></details><div v-if="task.disagreement&&!task.disagreement_resolved" class="notice warning">人机评价存在分歧，已进入结果复核。</div></div>
       </div><div v-if="canEditReview||recheck" class="rating-footer"><button v-if="recheck" class="secondary" :disabled="busy" @click="cancelRecheck">取消复核</button><button v-else class="secondary" :disabled="busy||!canEditReview" @click="action(()=>saveReview())">{{t('draft')}}</button><button class="primary" :disabled="busy||!canEditReview||!current.metrics.length" @click="submit">{{recheck?'保存复核评价':submitLabel}}<ArrowRight :size="16"/></button></div></section>
      </div><div class="workbench-bottom"><button class="text-button" v-if="!task.frozen&&rest" @click="rest=false;sessionSeconds=0">已连续评审 45 分钟，建议休息 · 知道了</button><span v-else-if="!task.frozen" title="前台评审时间，随评分保存">本题 {{duration}}{{estimate}}</span><span>已完成 {{doneCount}} / {{taskList.length}}</span><button class="text-button" :disabled="busy||recheck||nextIndex<0" @click="moveTo(nextIndex)">{{t('skip')}}<ChevronRight :size="13"/></button></div></template>
     </template>

     <ReviewChecklist v-if="page==='checklist'" :key="selectedId" :project-id="selectedId" :reviewer-only="reviewerOnly" @report="showReport" @import="go('import')" @locate="locateTask"/>
     <template v-if="page==='checks'">
      <div v-if="taskList.length" class="section-heading"><h2>{{pendingChecks.length?pendingChecks.length+' 条待检查':'检查通过'}}</h2><button class="secondary" :disabled="busy" @click="action(refreshChecks)">刷新检查</button></div><div v-if="!pendingChecks.length" class="empty-state"><h2 v-if="!taskList.length">尚未导入任务</h2><button v-if="!taskList.length&&!current.assignment" class="secondary" @click="go('import')">前往导入材料</button><button v-else-if="taskList.length" class="secondary" @click="go(current.assignment?'research':'export')">{{current.assignment?'回传评分':'报告与成果导出'}}</button></div><div v-for="r in pendingChecks" class="check-row"><div><strong>{{r.sample_id}} / {{r.response_id}}</strong><p>{{r.question}}</p><p v-if="r.flag_reason">复核原因 · {{r.flag_reason}}</p><span v-for="issue in r.issues" class="issue-label">{{issue}}</span></div><button class="secondary" :disabled="busy" @click="locateTask(r.id)">进入工作台<ArrowRight :size="15"/></button></div>
     </template>
    </template>
   </main>
   </template>
   </HomeDashboard>
  </div>
  <Transition name="toast"><div v-if="toast" class="toast-message" role="status"><CheckCircle2 :size="17"/>{{toast}}</div></Transition>
  <div v-if="modal" class="modal-backdrop" @click.self="modal=false"><form class="modal" role="dialog" aria-modal="true" :aria-label="t('newProject')" @submit.prevent="createProject"><div class="section-heading"><h2>{{t('newProject')}}</h2><button type="button" class="icon-button" :aria-label="t('cancel')" @click="modal=false"><X :size="20"/></button></div><label>{{t('name')}} *<input v-model="newForm.name" required maxlength="200" autofocus placeholder="例如：临床问答质量评价"/></label><label>{{t('description')}}<textarea v-model="newForm.description" rows="3" placeholder="记录研究目的与评审说明…"/></label><label>{{t('reviewer')}}<input v-model="newForm.reviewer_id" maxlength="80" required/></label><label>{{t('template')}}<select v-model="newForm.template"><option value="clinical">临床医学问答</option><option value="evidence">医学文献与证据评价</option><option value="advice">临床诊疗建议</option></select></label><div class="modal-footer"><button class="secondary" type="button" @click="modal=false">{{t('cancel')}}</button><button class="primary" :disabled="busy||!newForm.name.trim()||!newForm.reviewer_id.trim()">{{t('create')}}<ArrowRight :size="16"/></button></div>
    <div class="demo-choices"><span>加载虚构示例</span>
     <button type="button" v-for="[kind,label] in [['starter','完整盲评练习'],['clinical','临床问答'],['evidence','文献证据'],['pairwise','A/B 对比']]" class="text-button" :disabled="busy" @click="startDemo(kind)">{{label}}</button>
    </div></form></div>
  <aside v-if="completionOpen" class="notice completion-summary" aria-label="完成摘要">
   <CheckCircle2 :size="24"/><div><div role="status"><h2>已完成全部 {{taskList.length}} 条评价</h2></div>
   <div class="completion-actions"><button class="primary" @click="completionOpen=false;go(current?.assignment?'research':reviewerOnly?'checklist':'export')">{{current?.assignment?'回传评分':reviewerOnly?'查看清单':'报告与成果导出'}}</button><button class="secondary" @click="completionOpen=false">继续查看评价</button></div></div>
   <button class="icon-button completion-close" aria-label="关闭完成摘要" @click="completionOpen=false"><X :size="19"/></button>
  </aside>
  <div v-if="dialog" class="modal-backdrop" @click.self="closeDialog()">
   <form class="modal" role="dialog" aria-modal="true" aria-labelledby="workflow-dialog-title" @submit.prevent="dialogValid&&closeDialog(dialogText)">
    <div class="section-heading"><h2 id="workflow-dialog-title">{{dialog.title}}</h2><button type="button" class="icon-button" aria-label="关闭" @click="closeDialog()"><X :size="19"/></button></div>
    <p class="muted dialog-copy">{{dialog.message}}</p>
    <p v-if="dialog.expected!==undefined" class="dialog-project">{{dialog.expected}}</p>
    <label v-if="dialog.inputLabel">{{dialog.inputLabel}}<input v-model="dialogText" autofocus required autocomplete="off"/></label>
    <div class="modal-footer"><button type="button" class="secondary" @click="closeDialog()">取消</button><button class="primary" :disabled="!dialogValid">{{dialog.confirmLabel}}</button></div>
   </form>
  </div>
  <div v-if="standardsOpen" class="modal-backdrop" @click.self="standardsOpen=false"><section class="modal" role="dialog" aria-modal="true" aria-label="当前评分标准"><div class="section-heading"><h2>当前评分标准 · v{{current?.version}}</h2><button class="icon-button" aria-label="关闭评分标准" @click="standardsOpen=false"><X :size="19"/></button></div><details class="standard-detail"><summary>键盘快捷键</summary><p>1–9 选择评分；N 不适用；U 无法判断；Enter 输入理由或进入下一指标；Shift + Enter 换行；Ctrl + Enter 检查并提交；Alt + ←/→ 在筛选结果中切换任务；Esc 退出全屏。</p></details><div v-for="m in current?.metrics" class="standard-detail"><h3>{{m.name}}</h3><p>{{m.definition}}</p><ul><li v-for="o in m.scheme.options">{{o.label}} · {{o.description||o.value}}</li></ul></div></section></div>
  <div v-if="annotationOpen" class="modal-backdrop" @click.self="annotationOpen=false"><form class="modal" role="dialog" aria-modal="true" aria-label="添加错误标注" @submit.prevent="addAnnotation"><div class="section-heading"><h2>添加错误标注</h2><button class="icon-button" type="button" aria-label="关闭标注" @click="annotationOpen=false"><X :size="19"/></button></div><blockquote>{{selectedText}}</blockquote><label>错误类型<input v-model="annotation.type" list="error-types"/><datalist id="error-types"><option v-for="v in errorTypes">{{v}}</option></datalist></label><label>严重程度<select v-model="annotation.severity"><option>一般</option><option>轻度</option><option>严重</option></select></label><label>判断理由<textarea v-model="annotation.reason" rows="3" required/></label><label>参考证据或修正建议<textarea v-model="annotation.evidence" rows="2"/></label><button class="primary">保存标注</button></form></div>
 </div>
</template>
