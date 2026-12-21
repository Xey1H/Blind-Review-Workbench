<script setup lang="ts">
const {ui:localize}=useWorkspace()
import {useWorkspace} from './useWorkspace'
import {ref,computed,onMounted,onBeforeUnmount,watch,nextTick} from 'vue'
import {darkPalettes, lightPalettes} from './dashboardPalettes'
import {useOverlayFocus} from './useOverlayFocus'
import ProjectBookmarkEditor, { type Bookmark } from './ProjectBookmarkEditor.vue'
import {Pencil,Users,ChartColumn,Activity,BookOpen,Upload,SlidersHorizontal,ClipboardCheck,Download,Settings,ChevronLeft,ChevronRight,Plus,ChevronDown,ChevronUp,ArrowRight,ArrowUp,ArrowDown,GripVertical,X,Check,Sun,Moon,Layers,Clock,Cpu,MemoryStick,HardDrive,Github,ShieldCheck,FileText,Trash2,RotateCcw,RefreshCw,ExternalLink,FolderOpen,CheckCircle2} from 'lucide-vue-next'
type Obj=Record<string,any>
const props=defineProps<{reviewerOnly:boolean,projects:Obj[],current:Obj|null,busy:boolean,language:string,view:string,functionLabel:string}>()
const emit=defineEmits(['open','demo','new','navigate','back','home','delete','refresh','language','error','bookmarks-change'])
const defaultBackground='/backgrounds/moonlit-rooftop.jpg'
const defaults=()=>({title:'BioReview',theme:'dark',workspaceTheme:'dark',workspaceThemeVersion:2,palette:'slate',timezone:'Asia/Shanghai',background:defaultBackground,blur:0,brightness:100,saturation:100,overlay:15,cardOpacity:62,cardBlur:10,width:1400,columns:3,showStats:true,showHeaders:true,compact:false,widgets:{resources:false,datetime:true,greeting:false,workspace:true,results:true},order:['workspace','results'],collapsed:[] as string[]})
const ui=ref<Obj>(defaults()),ready=ref(false),editor=ref(false),editorTab=ref('background'),now=ref(new Date()),resource=ref<Obj>({}),saved=ref(''),backgroundUrl=ref(''),localBusy=ref(false),dragged=ref(''),configInput=ref<HTMLInputElement|null>(null)
const projectBookmarks=ref<Bookmark[]>([]),bookmarkStatus=ref('')

useOverlayFocus(()=>editor.value,'.hp-editor',()=>{editor.value=false})
const pendingBookmarks=new Map<string,{links:Obj[],timer:ReturnType<typeof setTimeout>}>()
let bookmarkSaveQueue=Promise.resolve()
let saveTimer:ReturnType<typeof setTimeout>|undefined,timeTimer:ReturnType<typeof setInterval>,resourceTimer:ReturnType<typeof setInterval>
watch(()=>props.current?.id,()=>{bookmarkStatus.value='';const next=props.current?.bookmarks||[];if(JSON.stringify(next)!==JSON.stringify(projectBookmarks.value))projectBookmarks.value=JSON.parse(JSON.stringify(next))},{immediate:true})
watch(projectBookmarks,()=>{if(!props.current?.id||JSON.stringify(projectBookmarks.value)===JSON.stringify(props.current.bookmarks||[]))return;bookmarkStatus.value='等待保存…';const pid=props.current.id;const links=JSON.parse(JSON.stringify(projectBookmarks.value));clearTimeout(pendingBookmarks.get(pid)?.timer);pendingBookmarks.set(pid,{links,timer:setTimeout(()=>{pendingBookmarks.delete(pid);queueBookmarks(pid,links)},350)})},{deep:true})
function queueBookmarks(pid:string,links:Obj[]){bookmarkSaveQueue=bookmarkSaveQueue.then(async()=>{try{bookmarkStatus.value='保存中…';saved.value='保存书签中…';const p=await request('/projects/'+pid,{method:'PATCH',body:JSON.stringify({bookmarks:links,revision_seq:props.current?.revision_seq??0})});emit('bookmarks-change',pid,p.bookmarks,p.revision_seq);saved.value='已保存';if(props.current?.id===pid)bookmarkStatus.value='已保存'}catch(e){saved.value='书签保存失败';if(props.current?.id===pid)bookmarkStatus.value='保存失败，请重试';fail(e)}});return bookmarkSaveQueue}
async function flushBookmarks(){for(const [pid,pending] of pendingBookmarks){clearTimeout(pending.timer);queueBookmarks(pid,pending.links)}pendingBookmarks.clear();await bookmarkSaveQueue}
async function finishEditor(){await flushBookmarks();await save();editor.value=false}
const groups:Obj={projects:{name:'评审项目',en:'Projects',description:'项目卡片、进度和继续评审'},workspace:{name:'评审工作空间',en:'Review workspace',description:'导入、量表与盲评工作台'},results:{name:'评审工具',en:'Results & tools',description:'清单、复核、协作与备份'}}
const infoWidgets=[{id:'resources',name:'系统资源',description:'CPU、内存、磁盘 · 每 5 秒更新',icon:Cpu},{id:'datetime',name:'日期与时间',description:'本地日期、时间与星期',icon:Clock},{id:'greeting',name:'问候语',description:'按时间显示简洁问候',icon:Sun}]
const backgrounds=[{name:'月夜天台（默认）',url:defaultBackground},{name:'远山',url:'/backgrounds/ridge.svg'},{name:'沙丘',url:'/backgrounds/dunes.svg'},{name:'森林',url:'/backgrounds/forest.svg'},{name:'纯色',url:''}]
const isDashboard=computed(()=>props.view==='projects'||props.view==='project')
const practiceOnly=computed(()=>props.reviewerOnly&&props.current?.demo==='starter')
const copy=(zh:string,en:string)=>props.language==='en'?en:zh
const phases=[
 ['01 研究设计与准备','01 Study design & preparation',['import','config','project-settings']],
 ['02 校准与人工盲评','02 Calibration & blind review',['workbench','checklist']],
 ['03 多人协作与仲裁','03 Collaboration & adjudication',['research']],
 ['04 揭盲与研究结果','04 Unblinding & results',['checks','export']]
] as const
const lifecycle=computed(()=>props.view==='project'&&!practiceOnly.value&&!props.current?.assignment)
const visibleGroups=computed(()=>props.view==='projects'?['projects']:lifecycle.value?phases.map((_,index)=>String(index)):['workspace'])
const projectGroups=computed(()=>Object.fromEntries(Object.entries(groups).filter(([id])=>id!=='projects')))
const showBookmarkRail=computed(()=>props.view==='workbench'&&!!props.current&&projectBookmarks.value.length>0)
const editorTabs=computed(()=>props.view==='workbench'?{bookmarks:'书签'}:{background:'背景与主题',widgets:'组件',layout:'布局'})
watch(()=>props.view,()=>{editor.value=false})
const isDark=computed(()=>ui.value.theme==='dark')
const cardOpacity=computed(()=>isDark.value?ui.value.cardOpacity:Math.max(86,ui.value.cardOpacity))
const palettes=computed(()=>isDark.value?darkPalettes:lightPalettes)
const activePalette=computed(()=>Object.hasOwn(palettes.value,ui.value.palette)?ui.value.palette:'slate')
const style=computed(()=>{
 const hex=palettes.value[activePalette.value]
 const rgb=[1,3,5].map(n=>parseInt(hex.slice(n,n+2),16))
 const mix=(base:number[],amount:number)=>rgb.map((v,i)=>Math.round(v*amount+base[i]*(1-amount))).join(',')
 const dark=isDark.value
 const lightTint=activePalette.value==='slate'?0:.06
 return {
  '--hp-palette':dark?hex:'rgb('+mix([221,228,238],lightTint*2)+')',
  '--hp-card-rgb':mix(dark?[15,23,35]:[243,246,251],dark?.22:lightTint),
  '--hp-cell-rgb':mix(dark?[5,12,25]:[224,232,242],dark?.15:lightTint),
  '--hp-accent':dark?'#93c5fd':'#1d4ed8',
  '--hp-width':ui.value.width+'px',
  '--hp-columns':ui.value.columns,
  // Keep light cards readable even over a dark or high-contrast wallpaper.
  '--hp-card-alpha':cardOpacity.value/100,
  '--hp-card-blur':ui.value.cardBlur+'px',
  '--hp-overlay':ui.value.overlay/100,
  '--hp-bg-filter':`blur(${ui.value.blur}px) brightness(${ui.value.brightness}%) saturate(${ui.value.saturation}%)`
 }
})
const totals=computed(()=>{if(props.view==='projects')return workload.value.reduce((s,p)=>({total:s.total+p.total,completed:s.completed+p.completed,flagged:s.flagged+p.flagged}),{total:0,completed:0,flagged:0});const p=props.projects.find(p=>p.id===props.current?.id);return {total:p?.total||0,completed:p?.completed||0,flagged:p?.flagged||0}})
const clock=computed(()=>now.value.toLocaleTimeString('zh-CN',{hour:'2-digit',minute:'2-digit',hour12:false,timeZone:ui.value.timezone}))
const day=computed(()=>now.value.toLocaleDateString(copy('zh-CN','en-US'),{month:'long',day:'numeric',weekday:'long',timeZone:ui.value.timezone}))
const greeting=computed(()=>{const hour=Number(clock.value.split(':')[0]);return hour<12?'早上好':hour<18?'下午好':'晚上好'})
const archive=ref(false)
const activeProjects=computed(()=>props.projects.filter(p=>!p.revealed_at))
const studyProjects=computed(()=>activeProjects.value.filter(p=>!p.demo))
const workload=computed(()=>studyProjects.value.length?studyProjects.value:activeProjects.value)
const shownProjects=computed(()=>props.projects.filter(p=>!!p.revealed_at===archive.value))
watch(()=>props.view,view=>{
 if(view==='projects'&&props.current)archive.value=!!props.current.revealed_at||!activeProjects.value.length
})
watch(()=>props.projects.length,(_,before)=>{
 if(props.projects.length&&(!before||!activeProjects.value.length))archive.value=!activeProjects.value.length
 if(!props.projects.length||props.projects.length===activeProjects.value.length)archive.value=false
})
function projectLabel(p:Obj){
 if(props.language==='en')return p.assignment?'Assignment':p.revealed_at?'Unblinded':p.demo?'Example':p.issued?'Team review':!p.total?'Awaiting import':p.completed===p.total?'Complete':'In progress'
 const labels=[]
 if(p.demo)labels.push('示例')
 if(p.pilot)labels.push('预评审')
 if(p.assignment)labels.push(p.completed===p.total&&!p.flagged?'待回传任务包':'任务包')
 if(p.revealed_at)labels.push('已揭盲')
 else if(p.issued)labels.push('多人评审')
 return labels.join(' · ')||(p.total?p.completed===p.total?'已评完':'进行中':'待导入')
}
function projectSummary(p:Obj){
 const date=new Date(p.updated_at||p.created_at).toLocaleDateString(copy('zh-CN','en-US'),{month:'long',day:'numeric'})
 return (p.demo?localize(p.description||''):p.description)||copy('评审者 ','Reviewer ')+p.reviewer_id+copy(' · 更新于 ',' · Updated ')+date
}
const info=computed(()=>props.projects.find(p=>p.id===props.current?.id)||props.current||{})
const practicing=computed(()=>props.current?.demo==='starter'&&!props.current.revealed_at&&!info.value.issued)
const nextStep=computed(()=>{
 const p=info.value
 if(p.revealed_at)return ''
 if(!p.total)return 'import'
 if(p.issued)return p.received===p.issued?'export':'research'
 if(p.completed===p.total)return p.flagged?'checks':practiceOnly.value?'checklist':p.assignment?'research':'export'
 if(!p.assignment&&!p.locked&&!p.config_confirmed&&!p.completed&&!p.started&&!p.demo)return 'config'
 return 'workbench'
})
const practiceAction=computed(()=>{
 const en=props.language==='en'
 if(nextStep.value==='workbench')return en?'Continue practice':'继续练习'
 if(nextStep.value==='checks')return en?'Review flags':'复核标记'
 if(nextStep.value==='checklist')return en?'View checklist':'查看清单'
 return en?'View report':'查看报告'
})
const cards=computed<Record<string,Array<{id:string,name:string,icon:any,color:string,hint:string}>>>(()=>{
 const p=info.value
 const assigned=p.assignment
 const {total,completed,flagged}=totals.value
 const en=props.language==='en'
 const reviewHint=en?(p.revealed_at?'Read only':`${completed} / ${total}`):p.revealed_at?'已揭盲 · 只读':!total?'等待导入':completed===total?'已完成':completed+' / '+total+' 已完成'
 const lightIcons:Record<string,string>={checks:'#92400e',config:'#4f46e5',research:'#4338ca','project-settings':'#475569'}
 const step=(id:string,name:string,english:string,icon:any,color:string,hint:string)=>({id,name:en?english:name,icon,color:isDark.value?color:lightIcons[id]||'#1d4ed8',hint:en&&id!=='workbench'?'':hint})
 return {
  workspace:practiceOnly.value?[
    step('workbench','盲评工作台','Blind review',BookOpen,'#60a5fa',reviewHint),
    step('checks','结果复核','Result checks',ClipboardCheck,'#fbbf24',flagged?flagged+' 条待复核':''),
    step('checklist','评审清单','Review checklist',FileText,'#60a5fa','')
  ]:assigned?[
    step('workbench','盲评工作台','Blind review',BookOpen,'#60a5fa',reviewHint),
    step('checks','结果复核','Result checks',ClipboardCheck,'#fbbf24',flagged?flagged+' 条待复核':''),
    step('research','回传评分','Return reviews',Users,'#60a5fa','评审者 '+p.reviewer_id)
  ]:[
    step('import','材料导入','Import materials',Upload,'#7dd3fc',total?total+' 条任务':'上传问答表或题库'),
    step('config','评审配置','Review configuration',SlidersHorizontal,'#a78bfa',(p.metrics?.length||0)+' 项指标 · '+(p.locked?'已锁定':p.config_confirmed?'已确认':'待确认')),
    step('workbench','盲评工作台','Blind review',BookOpen,'#60a5fa',reviewHint),
    step('export','报告与成果导出','Reports & exports',ChartColumn,'#7dd3fc',p.revealed_at?'查看模型比较':'揭盲与模型比较')
  ],
  results:[
    step('checklist','评审清单','Review checklist',FileText,'#60a5fa',''),
    ...assigned?[]:[
     step('checks','结果复核','Result checks',ClipboardCheck,'#fbbf24',flagged?flagged+' 条待复核':''),
     step('research','多人协作','Collaboration',Users,'#818cf8',p.issued?'已回收 '+p.received+' / '+p.issued+' 份':'')
    ],
    step('project-settings','项目设置与备份','Project settings',Settings,'#a6b6cb','')
  ]
 }
})
const progress=(p:Obj)=>p.total?Math.round(p.completed/p.total*100):0
const hostname=(url:string)=>{try{return new URL(url).hostname}catch{return url}}
const bytes=(n:number)=>n?(n/1024**3).toFixed(1)+' GiB':'—'
function phaseCards(group:string){
 if(!lifecycle.value)return cards.value[group]
 const all=Object.values(cards.value).flat()
 return phases[Number(group)][2].map(id=>all.find(item=>item.id===id)!)
}
const title=(g:string)=>lifecycle.value?phases[Number(g)][props.language==='en'?1:0]:props.language==='en'?groups[g].en:groups[g].name
function fail(e:any){emit('error',e.message||String(e))}
async function request(path:string,init:RequestInit={}){const r=await fetch('/api'+path,{...init,headers:init.body instanceof FormData?{}:{'Content-Type':'application/json'}});if(!r.ok){let b;try{b=await r.json()}catch{}throw new Error(typeof b?.detail==='string'?b.detail:'保存失败，请重试')}return r.json()}
async function save(){try{saved.value='保存中…';await request('/appearance',{method:'PUT',body:JSON.stringify(ui.value)});saved.value='已保存'}catch(e){saved.value='保存失败';fail(e)}}
watch(ui,()=>{if(!ready.value)return;saved.value='';clearTimeout(saveTimer);saveTimer=setTimeout(save,350)},{deep:true})
async function setWorkspaceTheme(theme:'light'|'dark'){ui.value.workspaceTheme=theme;await save()}
function toggleGroup(g:string){const i=ui.value.collapsed.indexOf(g);i<0?ui.value.collapsed.push(g):ui.value.collapsed.splice(i,1)}
function moveGroup(g:string,d:number){const a=ui.value.order as string[],i=a.indexOf(g),j=i+d;if(j>=0&&j<a.length)[a[i],a[j]]=[a[j],a[i]]}
function dropGroup(g:string){if(!dragged.value||dragged.value===g)return;const a=ui.value.order as string[];a.splice(a.indexOf(dragged.value),1);a.splice(a.indexOf(g),0,dragged.value);dragged.value=''}
function showEditor(tab='background'){editorTab.value=tab;editor.value=true}
async function uploadBackground(e:Event){const f=(e.target as HTMLInputElement).files?.[0];if(!f)return;localBusy.value=true;try{const fd=new FormData();fd.append('file',f);const r=await request('/backgrounds',{method:'POST',body:fd});ui.value.background=r.url}catch(e){fail(e)}finally{localBusy.value=false}}
function applyURL(){try{const url=new URL(backgroundUrl.value,location.origin);if(!['http:','https:'].includes(url.protocol))throw new Error('仅支持 HTTP 或 HTTPS 图片地址');ui.value.background=url.href; backgroundUrl.value=''}catch(e){fail(e)}}
function configExport(){const blob=new Blob([JSON.stringify({...ui.value,bookmarks:projectBookmarks.value},null,2)],{type:'application/json'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='bioreview-homepage.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}
async function configImport(e:Event){try{const f=(e.target as HTMLInputElement).files?.[0];if(!f)return;const d=JSON.parse(await f.text());if(!['light','dark'].includes(d.theme)||!Array.isArray(d.order)||!d.widgets||!d.order.every((g:string)=>g in groups||g==='examples'||g==='bookmarks'))throw new Error('请选择有效的 BioReview 首页配置');if(d.bookmarks?.some((b:Obj)=>!/^https?:\/\//i.test(b.url)))throw new Error('书签包含无效地址');ui.value=normalize(d);if(props.current&&Array.isArray(d.bookmarks))projectBookmarks.value=JSON.parse(JSON.stringify(d.bookmarks))}catch(e){fail(e)}}
function normalize(saved:Obj):Obj{const base=defaults();const {bookmarks:legacyBookmarks,...appearance}=saved;return {...base,...appearance,workspaceTheme:saved.workspaceThemeVersion===2?saved.workspaceTheme||'dark':'dark',workspaceThemeVersion:2,widgets:{...base.widgets,...saved.widgets},order:[...new Set([...(saved.order||base.order).filter((g:string)=>['workspace','results'].includes(g)),...base.order])],collapsed:(saved.collapsed||[]).filter((g:string)=>g in groups)}}
async function refreshResources(){try{resource.value=await request('/system')}catch{resource.value={}}}
function editorShortcut(e:KeyboardEvent){if(e.key==='Escape')editor.value=false}
onMounted(async()=>{window.addEventListener('keydown',editorShortcut);try{const saved=await request('/appearance');ui.value=normalize(saved);backgroundUrl.value='';ready.value=true;if(isDashboard.value&&ui.value.widgets.resources)await refreshResources()}catch(e){ready.value=true;fail(e)}timeTimer=setInterval(()=>now.value=new Date(),1000);resourceTimer=setInterval(()=>{if(isDashboard.value&&ui.value.widgets.resources&&!document.hidden)void refreshResources()},5000)})
onBeforeUnmount(()=>{void flushBookmarks();window.removeEventListener('keydown',editorShortcut);clearTimeout(saveTimer);clearInterval(timeTimer);clearInterval(resourceTimer);if(ready.value)void save()})
</script>

<template>
 <div :class="['hp-dashboard',isDark?'hp-dark':'hp-light',{'hp-compact':ui.compact,'hp-feature-mode':!isDashboard,'workspace-dark':!isDashboard&&ui.workspaceTheme==='dark','has-project-bookmarks':showBookmarkRail}]" :style="style">
  <div class="hp-background" :style="{backgroundImage:ui.background?'url('+JSON.stringify(ui.background)+')':'none',inset:ui.blur?'-'+Math.ceil(ui.blur*2)+'px':'0'}"></div><div class="hp-shade"></div>
  <nav v-if="showBookmarkRail" class="project-bookmark-rail" :aria-label="localize('当前项目书签')"><a v-for="b in projectBookmarks" :key="b.id" class="project-bookmark-tab" :href="b.url" target="_blank" rel="noopener noreferrer" :aria-label="localize(b.name)+localize('：')+b.url"><span class="project-bookmark-symbol" aria-hidden="true">{{localize(b.name).slice(0,2).toUpperCase()}}</span><span class="project-bookmark-details"><strong>{{localize(b.name)}}</strong><span>{{b.url}}</span></span><ExternalLink class="project-bookmark-open" :size="14" aria-hidden="true"/></a></nav>
  <div class="hp-container">
   <header v-if="view==='projects'||(isDashboard&&ui.widgets.resources)" class="hp-header">
    <div class="hp-resources">
     <template v-if="ui.widgets.resources">
     <div class="hp-resource"><Cpu :size="21"/><div><div><span>{{resource.cpu!==undefined?resource.cpu+'%':'—'}}</span><span>CPU</span></div><div><span>{{localize('本地')}}</span><span>{{language==='en'?'Load':'负载'}}</span></div><i><b :style="{width:(resource.cpu||0)+'%'}"></b></i></div></div>
     <div class="hp-resource"><MemoryStick :size="21"/><div><div><span>{{bytes(resource.memory_used)}}</span><span>{{language==='en'?'Used':'已用'}}</span></div><div><span>{{bytes(resource.memory_total)}}</span><span>{{language==='en'?'Total':'总量'}}</span></div><i><b :style="{width:(resource.memory_percent||0)+'%'}"></b></i></div></div>
     <div class="hp-resource"><HardDrive :size="21"/><div><div><span>{{resource.disk_free?(resource.disk_free/1024**4).toFixed(2)+' TiB':'—'}}</span><span>{{language==='en'?'Free':'可用'}}</span></div><div><span>{{resource.disk_total?(resource.disk_total/1024**4).toFixed(2)+' TiB':'—'}}</span><span>{{language==='en'?'Total':'总量'}}</span></div><i><b :style="{width:(resource.disk_percent||0)+'%'}"></b></i></div></div>
     </template>
     <div v-else-if="activeProjects.length" class="hp-workload">
      <strong v-if="!studyProjects.length">{{copy('示例练习','Practice')}}</strong>
      <strong v-else-if="totals.total>totals.completed">{{workload.filter(p=>p.total>p.completed).length}}{{copy(' 个项目待继续',' projects in progress')}}</strong>
      <strong v-else-if="!totals.flagged">{{totals.total?copy('评审已完成','Review complete'):copy('等待导入材料','Awaiting import')}}</strong>
      <span v-if="totals.total>totals.completed">{{copy('剩余 ','Remaining: ')}}{{totals.total-totals.completed}}{{copy(' 条','')}}</span><span v-if="totals.flagged">{{totals.flagged}}{{copy(' 条待复核',' flagged')}}</span>
     </div>
     <a class="hp-github-link" href="https://github.com/Xey1H/Blind-Review-Workbench" target="_blank" rel="noopener noreferrer" :aria-label="localize('打开 GitHub 仓库（新标签页）')" title="GitHub · Xey1H/Blind-Review-Workbench"><Github :size="22" aria-hidden="true"/></a>
    </div>
    <div v-if="ui.widgets.datetime" class="hp-clock"><Clock :size="24"/><div><strong>{{clock}}</strong><span>{{day}}</span></div></div>
    <button class="hp-header-settings" :aria-label="localize('刷新首页数据')" :title="localize('刷新数据')" :disabled="busy" @click="emit('refresh');if(ui.widgets.resources)refreshResources()"><RefreshCw :size="16"/></button>
   </header>
   <div v-if="isDashboard" class="hp-titlebar"><div><Activity :size="25"/><h1 v-if="view==='project'&&(practiceOnly||current?.assignment)">{{current?.demo?localize(current.name):current?.name}}</h1><template v-else-if="view==='project'"><h1><button class="hp-edit-title"  :title="localize('编辑项目资料')" @click="emit('navigate','project-settings')">{{current?.demo?localize(current.name):current?.name}} <Pencil :size="15"/></button></h1><button class="hp-edit-id" :title="localize('打开项目设置')" @click="emit('navigate','project-settings')">{{current?.reviewer_id}}</button></template><h1 v-else>{{reviewerOnly?localize('BioReview · 评审端'):ui.title}}</h1></div><div class="hp-title-actions"><button v-if="view==='project'" class="hp-back-projects" @click="emit('home')"><ChevronLeft :size="15"/>{{copy('全部项目','Projects')}}</button><button @click="emit('language')">{{language==='en'?'Chinese':'EN'}}</button><button :aria-label="localize('切换明暗主题')" :title="localize(isDark?'切换浅色':'切换深色')" @click="ui.theme=isDark?'light':'dark'"><Sun v-if="isDark" :size="17"/><Moon v-else :size="17"/></button><button :aria-label="language==='en'?'Customize dashboard':'自定义首页'" :title="language==='en'?'Appearance, widgets and layout':'背景、组件与布局'" @click="showEditor()"><SlidersHorizontal :size="16"/></button><button v-if="view==='projects'" @click="emit('navigate','settings')"><Settings :size="16"/>{{reviewerOnly?copy('软件更新','Updates'):copy('API 与软件设置','API & settings')}}</button><button v-if="view==='projects'" :title="copy('打开 .brtask 评审任务包、恢复 .bioreview 备份或管理回收站','Open .brtask assignments, restore .bioreview backups or manage trash')" @click="emit('navigate','library')"><FolderOpen :size="16"/>{{copy('导入与回收站','Import & trash')}}</button><button v-if="view==='projects'&&!reviewerOnly" :title="copy('打开他人发来的 .brtask 评审任务包','Open a .brtask review packet from a study lead')" @click="emit('navigate','library')">{{copy('打开任务包','Open packet')}}</button><button v-if="view==='projects'&&!reviewerOnly" class="hp-create" @click="emit('new')"><Plus :size="15"/>{{language==='en'?'New project':'新建项目'}}</button></div></div>
   <div v-if="isDashboard&&ui.widgets.greeting" class="hp-greeting"><h2>{{localize(greeting)}}{{localize('，')}}{{current?.reviewer_id||localize('研究者')}}{{localize('。')}}</h2></div>
   <header v-if="!isDashboard" class="hp-function-header"><button class="hp-return-project" @click="emit('back')"><ChevronLeft :size="18"/>{{['settings','library'].includes(view)?copy('全部项目','Projects'):copy('返回项目','Back to project')}}</button><div class="hp-function-breadcrumb"><span>{{['settings','library'].includes(view)?ui.title:(current?.demo?localize(current.name):current?.name)||ui.title}}</span><template v-if="view==='workbench'"><ChevronRight :size="14"/><strong>{{functionLabel}}</strong></template></div><template v-if="['workbench','checklist','checks'].includes(view)"><button v-for="item in [['workbench',copy('工作台','Review')],['checklist',copy('清单','Checklist')],['checks',copy('复核','Checks')]].filter(item=>item[0]!==view&&(!current?.assignment||item[0]!=='checklist'))" class="hp-return-project" :disabled="busy" @click="emit('navigate',item[0])">{{item[1]}}</button></template><button v-if="view==='workbench'" class="hp-manage-bookmarks" :aria-label="localize('管理书签')" @click="showEditor('bookmarks')"><BookOpen :size="15"/><span>{{copy('管理书签','Bookmarks')}}</span></button><div class="hp-workspace-theme" role="group" :aria-label="language==='en'?'Workspace appearance':'工作区明暗模式'"><button type="button" :aria-pressed="ui.workspaceTheme!=='dark'" :aria-label="language==='en'?'Light workspace':'明亮工作区'" @click="setWorkspaceTheme('light')"><Sun :size="15"/>{{language==='en'?'Light':'明'}}</button><button type="button" :aria-pressed="ui.workspaceTheme==='dark'" :aria-label="language==='en'?'Dark workspace':'暗色工作区'" @click="setWorkspaceTheme('dark')"><Moon :size="15"/>{{language==='en'?'Dark':'暗'}}</button></div></header>
   <slot v-if="!isDashboard" :workspace-dark="ui.workspaceTheme==='dark'" :set-theme="setWorkspaceTheme" :manage-bookmarks="()=>showEditor('bookmarks')"/>
   <div v-if="isDashboard" class="hp-groups">
    <section v-for="g in visibleGroups" :key="g" :class="['hp-group','hp-group-'+g,{'hp-dragging':dragged===g}]" @dragover.prevent @drop.prevent="dropGroup(g)">
     <div v-if="ui.showHeaders" class="hp-group-heading"><h2 v-if="g==='projects'" class="hp-project-heading">{{title(g)}}</h2><button v-else class="hp-group-toggle" :aria-expanded="!ui.collapsed.includes(g)" @click="toggleGroup(g)"><h2>{{title(g)}}</h2><ChevronDown v-if="!ui.collapsed.includes(g)" :size="14"/><ChevronUp v-else :size="14"/></button><button v-if="!lifecycle&&visibleGroups.length>1" class="hp-group-handle" draggable="true" :aria-label="localize('拖动分组排序')" :title="localize('拖动调整分组顺序')" @dragstart="dragged=g" @dragend="dragged=''"><GripVertical :size="15"/></button></div>
     <div v-if="g==='projects'&&projects.length>activeProjects.length" class="hp-filter" role="group" :aria-label="localize('项目阶段')">
      <button :aria-pressed="!archive" @click="archive=false">{{copy('进行中','Active')}} · {{activeProjects.length}}</button>
      <button :aria-pressed="archive" @click="archive=true">{{copy('已归档','Archived')}} · {{projects.length-activeProjects.length}}</button>
     </div>
     <div v-show="g==='projects'||!ui.collapsed.includes(g)||!ui.showHeaders">
      <div v-if="g==='projects'" class="hp-service-grid hp-project-grid">
       <div v-if="projects.length&&!shownProjects.length" class="hp-card hp-empty-project">{{localize(archive?'暂无已揭盲项目':'暂无进行中的项目')}}</div>
       <button v-if="reviewerOnly&&!archive&&!projects.some(p=>p.assignment)" class="hp-card hp-empty-project" @click="emit('navigate','library')"><FolderOpen :size="25"/><div><strong>{{localize('打开评审任务包')}}</strong><p>{{localize('导入 .brtask → 评分 → 回传结果')}}</p></div></button>
       <article v-for="p in shownProjects"  :key="p.id" class="hp-card hp-project-card"><button class="hp-service-main" @click="emit('open',p.id)"><div><h3 :title="p.demo?localize(p.name):p.name">{{p.demo?localize(p.name):p.name}}</h3><p :title="projectSummary(p)">{{projectSummary(p)}}</p></div><span :class="['hp-status',{'hp-status-complete':p.total&&p.completed===p.total}]">{{projectLabel(p)}}</span></button><div class="hp-project-progress">
        <span v-if="ui.showStats&&p.total">{{copy('已完成','Completed')}} {{p.completed}} / {{p.total}}</span>
        <i v-if="p.total" :title="progress(p)+'%'" :aria-label="progress(p)+'%'" role="progressbar" :aria-valuenow="progress(p)"><b :style="{width:progress(p)+'%'}"></b></i>
        <span v-if="p.flagged" class="hp-flagged">{{p.flagged}}{{copy(' 条待复核',' flagged')}}</span>
        <button :aria-label="localize('删除项目 ')+p.name" :title="localize('删除项目')" @click="emit('delete',p)"><Trash2 :size="12"/></button></div></article>
       <button v-if="!projects.length&&!reviewerOnly" :disabled="busy" class="hp-card hp-empty-project" @click="emit('demo')"><BookOpen :size="25"/><div><strong>{{localize('用示例数据走一遍')}}</strong></div><ArrowRight :size="18"/></button>

      </div>
      <div v-else class="hp-service-grid" :class="g==='results'?'hp-tools-grid':['hp-flow-grid',{'hp-assigned':current?.assignment||practiceOnly}]">
       <article v-for="item in phaseCards(g)" :key="item.id" class="hp-flow-card" :class="{'hp-card':lifecycle||g==='workspace','hp-next':nextStep===item.id,'hp-practice':practicing&&nextStep===item.id}">
        <button class="hp-service-main" :aria-current="nextStep===item.id?'step':undefined" @click="emit('navigate',item.id)">
         <span class="hp-service-icon" :style="{color:item.color}"><component :is="item.icon" :size="25"/></span>
         <div><h3>{{item.name}}</h3>
          <p v-if="practicing&&nextStep===item.id"><span>{{practiceAction}}</span><template v-if="item.id==='workbench'">{{localize(' · 剩余 ')}}{{info.total-info.completed}}{{localize(' 条')}}</template></p>
          <p v-else-if="nextStep===item.id||ui.showStats&&item.hint"><span v-if="nextStep===item.id">{{language==='en'?'Next':'下一步'}}{{ui.showStats&&item.hint?' · ':''}}</span>{{ui.showStats?item.hint:''}}</p>
         </div>
         <ArrowRight v-if="nextStep===item.id" :size="17" class="hp-flow-arrow"/>
        </button>
       </article>
      </div>

     </div>
    </section>
    <div v-if="!visibleGroups.length" class="hp-empty"><Layers :size="30"/><p>{{localize('项目组件已隐藏')}}</p><button :aria-label="localize('选择组件')" @click="showEditor('widgets')"><Plus :size="16"/>{{localize('选择组件')}}</button></div>
   </div>
   <details v-if="view==='project'&&current" class="hp-project-bookmarks" aria-labelledby="project-bookmarks-heading">
    <summary id="project-bookmarks-heading">{{localize('书签编辑 · ')}}{{projectBookmarks.length}}</summary>
    <ProjectBookmarkEditor :key="current.id" v-model="projectBookmarks" :status="bookmarkStatus"/>
   </details>
  </div>
  <div v-if="editor" class="hp-editor-backdrop" @click.self="editor=false"><aside class="hp-editor" role="dialog" aria-modal="true" :aria-label="localize(editorTab==='bookmarks'?'管理项目书签':'自定义首页')"><header><div><Settings :size="20"/><h2>{{localize(editorTab==='bookmarks'?'管理项目书签':'自定义首页')}}</h2></div><button :aria-label="localize('关闭首页设置')" @click="editor=false"><X :size="21"/></button></header><div class="hp-editor-tabs"><button v-for="(v,k) in editorTabs" :class="{active:editorTab===k}" @click="editorTab=String(k)">{{localize(String(v||''))}}</button></div><div class="hp-editor-body">
   <template v-if="editorTab==='background'"><h3>{{localize('主题')}}</h3><div class="hp-theme-buttons"><button :class="{selected:ui.theme==='light'}" @click="ui.theme='light'"><Sun :size="18"/>{{localize('浅色')}}<Check v-if="ui.theme==='light'" :size="15"/></button><button :class="{selected:ui.theme==='dark'}" @click="ui.theme='dark'"><Moon :size="18"/>{{localize('深色')}}<Check v-if="ui.theme==='dark'" :size="15"/></button></div><h3>{{localize('配色')}}</h3><div class="hp-palette-options"><button v-for="(color,key) in palettes" :key="key" :style="{background:color}" :class="{selected:activePalette===key}" :title="String(key)" :aria-label="localize('配色 ') + String(key)" @click="ui.palette=key"><Check v-if="activePalette===key" :size="15"/></button></div><h3>{{localize('背景图片')}}</h3><div class="hp-background-options"><button v-for="b in backgrounds" :key="b.name" :style="{backgroundImage:b.url?`url(${b.url})`:'none'}" :class="{selected:ui.background===b.url}" @click="ui.background=b.url"><span>{{localize(b.name)}}</span><Check v-if="ui.background===b.url" :size="15"/></button></div><label class="hp-upload"><Upload :size="17"/>{{localize(localBusy?'正在上传…':'上传本地背景')}}<input type="file" accept=".png,.jpg,.jpeg,.webp" :disabled="localBusy" @change="uploadBackground"/></label><small class="hp-help">{{localize('PNG、JPEG、WebP · 最大 10 MB')}}</small><div class="hp-url-input"><input v-model="backgroundUrl" :placeholder="localize('或粘贴背景图片 URL')" :aria-label="localize('背景图片地址')"/><button :disabled="!backgroundUrl" @click="applyURL">{{localize('应用')}}</button></div><p class="hp-help">{{localize('远程图片会从你填写的地址加载；离线使用请选择本地图片。')}}</p><h3>{{localize('背景滤镜')}}</h3><label v-for="f in [{key:'blur',name:'模糊',min:0,max:20,unit:'px'},{key:'brightness',name:'亮度',min:20,max:140,unit:'%'},{key:'saturation',name:'饱和度',min:0,max:200,unit:'%'},{key:'overlay',name:'遮罩',min:0,max:80,unit:'%'}]" class="hp-range-label"><span>{{localize(f.name)}}<strong>{{ui[f.key]}}{{f.unit}}</strong></span><input v-model.number="ui[f.key]" type="range" :min="f.min" :max="f.max"/></label><h3>{{localize('卡片表面')}}</h3><label class="hp-range-label"><span>{{localize('不透明度')}}<strong>{{cardOpacity}}%</strong></span><input :value="cardOpacity" type="range" :min="isDark?20:86" max="100" @input="ui.cardOpacity=Number(($event.target as HTMLInputElement).value)"/></label><label class="hp-range-label"><span>{{localize('背景模糊')}}<strong>{{ui.cardBlur}}px</strong></span><input v-model.number="ui.cardBlur" type="range" min="0" max="24"/></label></template>
   <template v-if="editorTab==='widgets'"><h3>{{localize('顶部信息组件')}}</h3><label v-for="w in infoWidgets" :key="w.id" class="hp-widget-choice"><span class="hp-widget-choice-icon"><component :is="w.icon" :size="20"/></span><span><strong>{{localize(w.name)}}</strong><small>{{localize(w.description)}}</small></span><input v-model="ui.widgets[w.id]" type="checkbox" role="switch" :aria-label="localize(w.name)"/></label><h3>{{localize('项目内功能组件')}}</h3><label v-for="(g,id) in projectGroups" class="hp-widget-choice"><span class="hp-widget-choice-icon"><Layers :size="20"/></span><span><strong>{{localize(g.name)}}</strong><small>{{localize(g.description)}}</small></span><input v-model="ui.widgets[id]" type="checkbox" role="switch" :aria-label="localize(g.name)"/></label><div class="hp-editor-note"><ShieldCheck :size="17"/><p>{{localize('隐藏组件不会删除数据。')}}</p></div></template>
   <template v-if="editorTab==='layout'"><h3>{{localize('页面')}}</h3><label>{{localize('首页标题')}}<input v-model="ui.title" maxlength="60"/></label><label class="hp-range-label"><span>{{localize('内容宽度')}}<strong>{{ui.width}}px</strong></span><input v-model.number="ui.width" type="range" min="960" max="1800" step="40"/></label><label>{{localize('每行卡片数')}}<select v-model.number="ui.columns"><option :value="2">{{localize('2 列')}}</option><option :value="3">{{localize('3 列')}}</option><option :value="4">{{localize('4 列')}}</option></select></label><label class="hp-toggle-row">{{localize('显示分组标题')}}<input v-model="ui.showHeaders" type="checkbox" role="switch"/></label><label class="hp-toggle-row">{{localize('显示卡片数据组件')}}<input v-model="ui.showStats" type="checkbox" role="switch"/></label><label class="hp-toggle-row">{{localize('紧凑间距')}}<input v-model="ui.compact" type="checkbox" role="switch"/></label><h3>{{localize('分组顺序')}}</h3><div v-for="(g,i) in ui.order" class="hp-order-row" draggable="true" @dragstart="dragged=g" @dragover.prevent @drop.prevent="dropGroup(g)" @dragend="dragged=''"><GripVertical :size="16"/><span>{{localize(groups[g].name)}}</span><button :disabled="i===0" :aria-label="localize('上移分组')" @click="moveGroup(g,-1)"><ArrowUp :size="15"/></button><button :disabled="i===ui.order.length-1" :aria-label="localize('下移分组')" @click="moveGroup(g,1)"><ArrowDown :size="15"/></button></div><p class="hp-help">{{localize('拖动分组可调整顺序。')}}</p><h3>{{localize('配置文件')}}</h3><div class="hp-config-actions"><button @click="configExport"><Download :size="15"/>{{localize('导出配置')}}</button><button @click="configInput?.click()"><Upload :size="15"/>{{localize('导入配置')}}</button><input ref="configInput" type="file" accept=".json" hidden @change="configImport"/></div><button class="hp-reset-button" @click="ui=defaults()"><RotateCcw :size="14"/>{{localize('恢复首页默认设置')}}</button></template>
   <ProjectBookmarkEditor v-if="view==='workbench'&&editorTab==='bookmarks'&&current" :key="current.id" v-model="projectBookmarks" :status="bookmarkStatus"/>
  </div><footer><span><CheckCircle2 :size="14"/>{{localize(saved||'自动保存')}}</span><button class="hp-save-button" @click="finishEditor">{{localize('完成')}}</button></footer></aside></div>
 </div>
</template>
