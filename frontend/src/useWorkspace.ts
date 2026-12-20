import { shallowReactive, ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {LayoutGrid, Upload, SlidersHorizontal, BookOpen, ClipboardCheck, Download, ArrowRight} from 'lucide-vue-next'
import { marked } from 'marked'
import DOMPurify from 'dompurify'
import { messages,translateLabel } from './i18n'
import type MetricWizard from './MetricWizard.vue'
import {useDialog} from './useDialog'
import {filteredRows,adjacentIndex,ratingProblem} from './reviewFlow'
import {useOverlayFocus} from './useOverlayFocus'
import {provide,inject,type InjectionKey} from 'vue'
const key:InjectionKey<ReturnType<typeof createWorkspace>>=Symbol('workspace')
export function useWorkspace(){return inject(key)!}
export function createWorkspace(){
type Obj = Record<string, any>
const route=useRoute(), router=useRouter()
const lang=ref<'zh'|'en'>((localStorage.getItem('bioreview-language') as 'en')||'zh')
const ui=(label:string,values?:Record<string,string|number>)=>translateLabel(lang.value,label,values)
const t=(key:PropertyKey)=>messages[lang.value][key as keyof typeof messages.zh]||String(key)
const page=computed(()=>String(route.params.page||'projects'))
const nav=[{id:'projects',icon:LayoutGrid},{id:'import',icon:Upload},{id:'config',icon:SlidersHorizontal},{id:'workbench',icon:BookOpen},{id:'checks',icon:ClipboardCheck},{id:'export',icon:Download}]
const reviewerOnly=ref(false)
const projects=ref<Obj[]>([]), current=ref<Obj|null>(null), taskList=ref<Obj[]>(shallowReactive([])), presets=ref<Obj>({metrics:[],templates:{},custom_templates:{}})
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
function translated(record:Obj){const row=taskList.value.find(t=>t.id===record.task_id);if(row)taskList.value[taskList.value.indexOf(row)]={...row,translations:{...row.translations,[record.scope]:record}}}
watch(translationModes,()=>selectedText.value='',{deep:true})
const fontSize=ref(Math.max(12,Math.min(24,Number(localStorage.getItem('bioreview-font'))||17))), textSearch=ref(''), selectedText=ref(''), selectedAnswer=ref('A'), annotation=ref<Obj>({type:'医学事实错误',severity:'一般',reason:'',evidence:''}), annotationOpen=ref(false), selectionStart=ref(-1)
const build=ref<Obj>({}),importMode=ref<'table'|'generate'>('table'),reportOptions=ref<Obj>({}),balanceAB=ref(true),importErrors=ref<string[]>([]),seed=ref('')
const cleaning=ref({merge:false,skip_blank:false,redact:false})
const anchorSource=ref(''),anchorPercent=ref(10)
const preview=ref<Obj|null>(null), mapping=ref<Obj>({}), answerFields=ref<string[]>([]), pairwise=ref(false), randomize=ref(false), importName=ref('')
const {dialog,dialogText,ask,closeDialog,dialogValid}=useDialog()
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
 if(init.method==='PATCH'&&typeof init.body==='string'&&current.value?.id&&path==='/projects/'+current.value.id){
  const fields=JSON.parse(init.body)
  if(!('position' in fields))init.body=JSON.stringify({...fields,revision_seq:current.value.revision_seq??0})
 }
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
const submitLabel=computed(()=>ui(task.value?.review?.status!=='completed'&&doneCount.value+1===taskList.value.length?'提交并完成':nextIndex.value<0?'提交本条':'提交并下一条'))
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
const optionalFields=['labs','context','reference_answer','evidence','references','specialty','instructions','rubric','conversation','metadata']
const fieldLabels=computed<Obj>(()=>lang.value==='en'?{labs:'Lab tests',sample_id:'Sample ID',question:'Question',response:'Answer',response_id:'Answer ID',context:'Case history',reference_answer:'Reference answer',evidence:'Evidence',references:'References',specialty:'Specialty',instructions:'Instructions',rubric:'Case rubric',conversation:'Conversation',metadata:'Metadata'}:{labs:'检验指标',sample_id:'样本编号',question:'医学问题',response:'待评价回答',response_id:'回答编号',context:'病例背景',reference_answer:'参考答案',evidence:'原始证据',references:'参考文献',specialty:'医学专科',instructions:'评审说明',rubric:'病例评分标准',conversation:'多轮对话',metadata:'附加备注'})
const date=(s:string)=>new Date(s).toLocaleDateString(lang.value==='zh'?'zh-CN':'en-US',{month:'short',day:'numeric'})
const percent=(p:Obj)=>p.total?Math.round(p.completed/p.total*100):0
async function refreshProjects(){projects.value=await api('/projects')}
async function openProject(id:string,target='project'){
 if(saveTimer||pendingSaves||saveState.value==='保存失败，请重试'){clearTimeout(saveTimer);saveTimer=undefined;await saveReview(false)}
 await action(async()=>{if(id!==selectedId.value){anchorSource.value='';preview.value=null;importedCount.value=0;importMode.value='table';reportOptions.value={};pairwise.value=false;balanceAB.value=true;randomize.value=false;}filter.value='all';completionOpen.value=false;current.value=await api('/projects/'+id);selectedId.value=id;localStorage.setItem('bioreview-project',id); taskList.value=shallowReactive(await api('/projects/'+id+'/tasks'));config.value=clone(current.value!.metrics);configDirty.value=false;position.value=Math.min(current.value!.position||0,Math.max(0,taskList.value.length-1));loadReview();await go(target)})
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
 return n&&seconds.length?ui(' · 剩余 {count} 条，约 {minutes} 分钟',{count:n,minutes:Math.ceil(n*seconds.reduce((a,b)=>a+b,0)/seconds.length/60)}):''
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
  body.revision_seq=taskList.value.find(row=>row.id===tid)?.revision_seq??0
  const result=await api(`/projects/${pid}/tasks/${tid}/${revision?'revision':'review'}`,{method:revision?'POST':'PUT',body:JSON.stringify(revision?{...body,opinion:revisionOpinion}:body)})
  if(result.snapshot_warning)error.value=result.snapshot_warning
  if(selectedId.value===pid){const i=taskList.value.findIndex(t=>t.id===tid);if(i>=0)taskList.value[i]=result
   if(task.value?.id===tid){saveState.value=JSON.stringify(review.value)===unsent||submit?t('saved'):'等待保存…';if(submit){current.value!.locked=true;loadingReview=true;review.value.status='completed';await nextTick();loadingReview=false}}
  }
  const summary=projects.value.find(project=>project.id===pid)
  if(summary&&selectedId.value===pid){
   summary.completed=doneCount.value
   summary.flagged=filteredRows(taskList.value,'flagged').length
   summary.started=true
   if(submit){
    const fresh=await api('/projects/'+pid)
    if(current.value?.id===pid)Object.assign(current.value,{protocol_versions:fresh.protocol_versions,locked:true})
    summary.locked=true
   }
  }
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
 if(m.reason_required)return ui(requirement+' · 需理由')
 if(m.low_reason)return ui(requirement+' · 低分或风险需理由')
 return ui(requirement)
}
const commonRule=computed(()=>{
 const items=config.value
 if(items.length<2)return ''
 const rule=scaleRule(items[0])
 return items.every(m=>scaleRule(m)===rule)?rule:''
})
function schemeSummary(s:Obj){
 if(s.kind==='level')return s.options.length+ui(' 级')
 if(s.kind==='numeric')return s.min+' – '+s.max+ui(' 分')
 const labels:Obj={binary:'是 / 否',category:'分类',ab:'A/B 偏好',rubric:'多选条目',multi:'多选分类',custom:'自定义选项'}
 return ui(labels[s.kind]||s.kind)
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
async function previewFile(f:File){importErrors.value=[];preview.value=null;importedCount.value=0;seed.value=crypto.randomUUID();await action(async()=>{const fd=new FormData();fd.append('file',f);preview.value=await api('/projects/'+selectedId.value+'/preview',{method:'POST',body:fd});mapping.value=clone(preview.value!.mapping);answerFields.value=preview.value!.candidates?.length?preview.value!.candidates:preview.value!.mapping.response?[preview.value!.mapping.response]:[];importName.value=f.name;pairwise.value=current.value?.metrics.some((m:Obj)=>m.scheme.kind==='ab')||false;randomize.value=false})}
async function doImport(){importErrors.value=[];await action(async()=>{const r=await api('/projects/'+selectedId.value+'/import',{method:'POST',body:JSON.stringify({...cleaning.value,token:preview.value!.token,mapping:mapping.value,answers:answerFields.value,pairwise:pairwise.value,generate_ids:!mapping.value.sample_id,randomize:randomize.value,anchor_source:anchorSource.value,anchor_percent:anchorPercent.value,balance_ab:balanceAB.value,seed:seed.value})});preview.value=null;importedCount.value=r.count;await refreshProjects();await openProject(selectedId.value,'import')})}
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
async function saveConfig(start=false){await action(async()=>{current.value=await api('/projects/'+selectedId.value,{method:'PATCH',body:JSON.stringify({metrics:config.value,safety_enabled:current.value!.safety_enabled!==false})});configDirty.value=false;loadReview();await refreshProjects();notify(t('saved'));if(start)await go(taskList.value.length?'workbench':'import')})}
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
function paragraphOffset(raw:string,index:number){
 if(!index)return 0
 const prefix=raw.split(/\n\s*\n/).slice(0,index).join('\n\n')+'\n\n'
 return new DOMParser().parseFromString(htmlText(prefix),'text/html').body.textContent?.length||0
}
function answerHtml(raw:string,answer:string,base=0){
 const doc=new DOMParser().parseFromString(htmlText(raw,true),'text/html'),walker=doc.createTreeWalker(doc.body,NodeFilter.SHOW_TEXT),nodes:Text[]=[]
 while(walker.nextNode())nodes.push(walker.currentNode as Text)
 let offset=base
 const annotations=(review.value.annotations||[]).filter((a:Obj)=>(a.answer||'A')===answer&&a.start>=0&&a.end>a.start)
 for(const node of nodes){
  const start=offset,end=start+node.data.length;offset=end
  const ranges=annotations.filter((a:Obj)=>a.start<end&&a.end>start)
  if(!ranges.length)continue
  const points=[...new Set<number>([start,end,...ranges.flatMap((a:Obj)=>[Math.max(start,a.start),Math.min(end,a.end)])])].sort((a,b)=>a-b)
  const frag=doc.createDocumentFragment()
  for(let i=0;i<points.length-1;i++){const left=points[i],right=points[i+1],a=ranges.find((r:Obj)=>r.start<=left&&r.end>=right),text=node.data.slice(left-start,right-start)
   if(a){const mark=doc.createElement('mark');mark.className=a.severity==='严重'?'annotation-highlight severe':'annotation-highlight';mark.dataset.annotation=a.id;mark.title=ui(a.type)+' · '+ui(a.severity);mark.tabIndex=0;mark.textContent=text;frag.append(mark)}else frag.append(doc.createTextNode(text))}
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
 if(text&&anchor?.parentElement?.closest('.source-pane')&&selection?.focusNode&&anchor.parentElement.closest('.source-pane')?.contains(selection.focusNode)){evidenceQuote.value=text;return}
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
 selectionStart.value=Number(host.dataset.offset||0)+prefix.toString().length+raw.indexOf(text)
 selectedAnswer.value=host.dataset.answer==='B'?'B':'A'
}
function addAnnotation(){if(!selectedText.value||!canEditReview.value||busy.value)return;snapshotAnnotations();review.value.annotations.push({...clone(annotation.value),source_quote:evidenceQuote.value,text:selectedText.value,start:annotation.value.turn?-1:selectionStart.value,end:selectionStart.value+selectedText.value.length,offset_basis:'rendered_text_content',answer:selectedAnswer.value,id:crypto.randomUUID()});annotationOpen.value=false;evidenceQuote.value='';selectedText.value='';window.getSelection()?.removeAllRanges();annotation.value={type:'医学事实错误',severity:'一般',reason:'',evidence:''}}
async function refreshChecks(){if(selectedId.value)checkRows.value=await api('/projects/'+selectedId.value+'/checks')}
async function saveSettings(silent=false){await api('/settings',{method:'PUT',body:JSON.stringify(settings.value)});settings.value=await api('/settings');if(!silent)notify(t('settingsSaved'))}
async function testConnection(){
 if(busy.value||connectionPending.value)return
 connectionState.value='saving';connectionMessage.value='正在保存当前配置…';error.value=''
 try{
  await saveSettings(true)
  connectionState.value='testing';connectionMessage.value=ui('正在连接模型，请稍候（超时设置：{timeout} 秒）…',{timeout:settings.value.timeout})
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
async function runAI(){await action(async()=>{clearTimeout(saveTimer);saveTimer=undefined;await saveReview();aiResult.value=await api(`/projects/${selectedId.value}/tasks/${task.value.id}/ai`,{method:'POST',body:JSON.stringify({operation:current.value!.mode==='independent'?'independent':aiOp.value,consent:consent.value})});taskList.value=shallowReactive(await api('/projects/'+selectedId.value+'/tasks'));notify('AI结果已独立保存')})}
function focusSubmit(){void nextTick(()=>document.querySelector<HTMLButtonElement>('.rating-footer .primary')?.focus())}
const readingMode=ref(0),evidenceQuote=ref('')
const undoStack:Obj[][]=[],redoStack:Obj[][]=[]
function snapshotAnnotations(){undoStack.push(clone(review.value.annotations));if(undoStack.length>60)undoStack.shift();redoStack.length=0}
function removeAnnotation(index:number){snapshotAnnotations();review.value.annotations.splice(index,1)}
watch(()=>task.value?.id,()=>{undoStack.length=redoStack.length=0;evidenceQuote.value=''})
function shortcuts(e:KeyboardEvent){
 if(e.defaultPrevented||e.isComposing||page.value!=='workbench')return
 const target=e.target as HTMLElement
 if(e.key==='?'&&standardsOpen.value){e.preventDefault();standardsOpen.value=false;return}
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
 if(e.ctrlKey&&['z','y'].includes(e.key.toLowerCase())&&canEditReview.value){
  const undo=e.key.toLowerCase()==='z',stack=undo?undoStack:redoStack
  if(stack.length){e.preventDefault();(undo?redoStack:undoStack).push(clone(review.value.annotations));review.value.annotations=stack.pop()}
  return
 }
 if(!e.ctrlKey&&!e.altKey&&!e.metaKey&&task.value){
  if(e.key==='?'){e.preventDefault();standardsOpen.value=!standardsOpen.value}
  if(e.key==='/'){e.preventDefault();toggleSearch()}
  if(['[',']'].includes(e.key)){e.preventDefault();readingMode.value=(readingMode.value+(e.key==='['?2:1))%3;sourceHidden.value=false}
  if(e.key.toLowerCase()==='f'&&canEditReview.value){e.preventDefault();readingMode.value=0;review.value.flag=!review.value.flag;nextTick(()=>document.querySelector<HTMLTextAreaElement>('#flag-reason')?.focus())}
 }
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
onMounted(async()=>{loading.value=true;await action(async()=>{build.value=await api('/version');reviewerOnly.value=build.value.reviewer;await refreshProjects();presets.value=await api('/presets');if(selectedId.value&&projects.value.some(p=>p.id===selectedId.value)){current.value=await api('/projects/'+selectedId.value);taskList.value=shallowReactive(await api('/projects/'+selectedId.value+'/tasks'));config.value=clone(current.value!.metrics);position.value=Math.min(current.value!.position||0,Math.max(0,taskList.value.length-1));loadReview()}else selectedId.value='';if(!['projects','library','settings'].includes(page.value)&&!current.value)await go('projects');if(page.value==='checks'||page.value==='export')await refreshChecks();if(page.value==='settings'&&!reviewerOnly.value)settings.value=await api('/settings')});loading.value=false;window.addEventListener('keydown',shortcuts);window.addEventListener('beforeunload',beforeUnload);document.addEventListener('selectionchange',captureSelection)})
onBeforeUnmount(()=>{window.removeEventListener('keydown',shortcuts);window.removeEventListener('beforeunload',beforeUnload);removeRouteGuard();clearTimeout(saveTimer);clearTimeout(annotationTimer);document.removeEventListener('selectionchange',captureSelection);closeDialog()})
 const workspace={selectedAnswer,selectionStart,cleaning,paragraphOffset,readingMode,evidenceQuote,removeAnnotation,ui,notify,anchorSource,anchorPercent,previewFile,action, activeAnnotationId, addAnnotation, addMetric, aiOp, aiResult, annotation, annotationOpen, answerCandidates, answerFields, answerHtml, answerText, api, ask, balanceAB, build, busy, canEditReview, cancelRecheck, captureSelection, changeFilter, changeMode, changeScheme, clearConnectionResult, clone, closeDialog, commonRule, compareAnswers, completed, completionOpen, config, configDirty, connectionMessage, connectionPending, connectionState, consent, createProject, current, defaultErrorTypes, deleteProject, detected, dialog, dialogText, dialogValid, doImport, doneCount, downloadErrors, dragOver, dropFile, duration, error, errorTypes, estimate, extraKeys, fieldLabels, filter, filteredPosition, filteredTasks, focusAnnotation, focusSubmit, fontSize, generated, generating, go, hitCount, hitPosition, htmlText, importErrors, importMode, importName, importedCount, jumpHit, lang, loading, locateAnnotation, locateTask, mapping, modal, moveTo, nav, newForm, newScheme, nextIndex, openManagedProject, openProject, opinion, page, pairwise, pendingChecks, position, presets, preview, previousIndex, projectChanged, projects, providerChanged, randomize, recheck, recheckError, recheckOpinionInput, refreshChecks, refreshManager, refreshProjects, reorder, reportOptions, rest, review, reviewerOnly, route, runAI, saveConfig, saveReview, saveSettings, saveState, saveTemplate, scaleRule, schemeSummary, search, searchInput, searchOpen, searchShortcut, selectedId, selectedText, sessionSeconds, setImportMode, settings, showReport, sourceHidden, sourceText, standardsOpen, startDemo, startRecheck, submit, submitLabel, t, task, taskList, templateChoice, testConnection, textSearch, toast, toggleSearch, translated, translatedText, translationModes, updateStudy, uploadAttachment, uploadFile, useTemplate, wizard, workbenchExpanded}
 provide(key,workspace)
 return workspace
}
