<script setup lang="ts">
import CalibrationGate from '../CalibrationGate.vue'
import Conversation from '../Conversation.vue'
import MetricWizard from '../MetricWizard.vue'
import TranslationToolbar from '../TranslationToolbar.vue'
import ReviewRecord from '../ReviewRecord.vue'
import {SlidersHorizontal, BookOpen, Search, ArrowRight, ChevronRight, ChevronLeft, FileText, X, Flag, CircleHelp, Highlighter, Sparkles, PanelLeftClose, Maximize2, Minimize2, Sun, Moon, Columns2, PanelLeftOpen, ChevronDown} from 'lucide-vue-next'
import {useWorkspace} from '../useWorkspace'
type Obj=Record<string,any>
const {selectedAnswer,selectionStart,paragraphOffset,readingMode,evidenceQuote,removeAnnotation,ui, lang, t, reviewerOnly, projects, current, taskList, selectedId, loading, busy, error, search, standardsOpen, position, filter, review, saveState, recheck, opinion, searchOpen, searchInput, recheckOpinionInput, recheckError, activeAnnotationId, sourceHidden, compareAnswers, workbenchExpanded, wizard, translationModes, sourceText, answerText, translatedText, translated, fontSize, textSearch, selectedText, annotation, annotationOpen, consent, aiResult, aiOp, api, action, go, completed, task, filteredTasks, filteredPosition, previousIndex, nextIndex, canEditReview, doneCount, submitLabel, changeFilter, fieldLabels, startRecheck, cancelRecheck, sessionSeconds, rest, duration, estimate, saveReview, moveTo, submit, htmlText, hitCount, hitPosition, jumpHit, toggleSearch, searchShortcut, answerHtml, focusAnnotation, locateAnnotation, captureSelection, runAI, focusSubmit}=useWorkspace()
defineProps<{workspaceDark:boolean,setTheme:Function,manageBookmarks:Function}>()
import {ref,computed,watch,nextTick} from 'vue'
import {visibleMetrics} from '../reviewFlow'
import {missingReferences} from '../clinical'
import CaseViewer from '../CaseViewer.vue'
const label=(zh:string,en:string)=>lang.value==='en'?en:zh
const line=ref(1.75),gap=ref(12),widths=ref([30,30])
const readingSettingsOpen=ref(false)
const key=computed(()=>'bioreview-widths-'+(task.value?.response_b?'ab':'single'))
watch(key,()=>{try{const stored=JSON.parse(localStorage.getItem(key.value)||'null');widths.value=stored?.length===2?stored:[30,30]}catch{widths.value=[30,30]}},{immediate:true})
const grid=computed(()=>sourceHidden.value?'':readingMode.value===2?'1fr 1fr':`${widths.value[0]}% 6px minmax(0,1fr) ${readingMode.value?'':`6px ${widths.value[1]}%`}`)
function adjust(side:number,value:number){
 widths.value[side]=Math.min(75-widths.value[1-side],Math.max(17,value));localStorage.setItem(key.value,JSON.stringify(widths.value))
}
function resize(event:PointerEvent,side:number){
 const handle=event.currentTarget as HTMLElement,rect=handle.parentElement!.getBoundingClientRect()
 handle.setPointerCapture(event.pointerId)
 handle.onpointermove=move=>{if(handle.hasPointerCapture(move.pointerId))adjust(side,(side?rect.right-move.clientX:move.clientX-rect.left)*100/rect.width)}
}
const positions=new Map<string,number[]>()
const panes=()=>Array.from(document.querySelectorAll<HTMLElement>('.review-columns .pane-scroll'))
watch(()=>task.value?.id,async(id,old)=>{
 if(old)positions.set(old,panes().map(element=>element.scrollTop))
 await nextTick();panes().forEach((pane,index)=>pane.scrollTop=positions.get(id)?.[index]||0)
},{flush:'pre'})
function locate(entry:Obj){
 const mark=document.querySelector<HTMLElement>(`[data-annotation="${CSS.escape(entry.id)}"]`)
 mark?.scrollIntoView({behavior:'smooth',block:'center'});mark?.animate([{opacity:.25},{opacity:1}],{duration:600,iterations:2})
 if(entry.source_quote){
  const source=Array.from(document.querySelectorAll<HTMLElement>('.source-pane .markdown,.source-pane .message')).find(element=>element.textContent?.includes(entry.source_quote))
  const details=source?.closest('details');if(details)details.open=true
  source?.scrollIntoView({behavior:'smooth',block:'center'});source?.animate([{opacity:.3},{opacity:1}],{duration:800})
 }
}
function focusClaim(claim:Obj){
 for(const [selector,quote] of [['.answer-text',claim.claim_text],['.source-pane .markdown',claim.source_quote]]){
  if(!quote)continue
  const host=Array.from(document.querySelectorAll<HTMLElement>(selector)).find(element=>element.textContent?.includes(quote))
  if(!host)continue
  const details=host.closest('details');if(details)details.open=true
  host.scrollIntoView({block:'center',behavior:'smooth'})
  const walker=document.createTreeWalker(host,NodeFilter.SHOW_TEXT)
  while(walker.nextNode()){
   const node=walker.currentNode as Text,start=node.data.indexOf(quote)
   if(start<0)continue
   const range=new Range();range.setStart(node,start);range.setEnd(node,start+quote.length)
   const mark=document.createElement('mark');range.surroundContents(mark);setTimeout(()=>mark.replaceWith(...Array.from(mark.childNodes)),1800);break
  }
 }
}
function draftClaim(claim:Obj){
 const answer=Array.from(document.querySelectorAll<HTMLElement>('[data-answer]')).find(node=>node.textContent?.includes(claim.claim_text))
 if(!answer)return
 selectedAnswer.value=answer.dataset.answer||'A';selectionStart.value=Number(answer.dataset.offset||0)+answer.textContent!.indexOf(claim.claim_text)
 selectedText.value=claim.claim_text;evidenceQuote.value=claim.source_quote;annotation.value.reason=claim.explanation;annotationOpen.value=true
}
function turn(text:string,index:number){if(!canEditReview.value)return;selectedText.value=text;annotation.value.turn=index;evidenceQuote.value=text;annotationOpen.value=true}
const unresolved=computed(()=>missingReferences(answerText.value,[task.value?.evidence,task.value?.references].join(' ')))
const headings=computed(()=>answerText.value.split('\n').filter(text=>text.trim()).filter((text,index)=>/^#/.test(text)||index%5===0))
function jump(text:string){Array.from(document.querySelectorAll('.answer-text :is(p,h1,h2,h3,h4)')).find(node=>node.textContent?.includes(text.replace(/^#+\s*/,'')))?.scrollIntoView({block:'center'})}
function jumpToHeading(event:Event){
 const select=event.target as HTMLSelectElement
 if(select.value)jump(select.value)
 select.value=''
}
</script>
<template>
<template v-if="current">
      <CalibrationGate v-if="current.calibration?.length&&!current.calibrated"/><div v-else-if="!task||filteredPosition<0" class="empty-state"><BookOpen :size="38"/><h2>{{ui(taskList.length?'该筛选下暂无任务':'尚未导入材料')}}</h2><button v-if="taskList.length" class="primary" @click="filter='all';changeFilter()">{{ui('查看全部任务')}}</button><button v-else class="primary" @click="go('import')">{{ui('前往导入材料')}}</button></div>
      <template v-else><div class="task-toolbar"><div class="task-position"><button class="icon-button" :disabled="previousIndex<0||busy||recheck" :title="t('back')" @click="moveTo(previousIndex)"><ChevronLeft :size="18"/></button><select :value="position" :disabled="busy||recheck" :aria-label="ui('当前任务')" @change="moveTo(Number(($event.target as HTMLSelectElement).value))"><option v-for="item in filteredTasks.slice(Math.max(0,filteredPosition-75),filteredPosition+76)" :value="item.index">{{item.sample_id}} / {{item.response_id}}</option></select><button class="icon-button" :disabled="nextIndex<0||busy||recheck" :title="t('next')" @click="moveTo(nextIndex)"><ChevronRight :size="18"/></button><input v-if="filteredTasks.length>151" type="number" min="1" :max="filteredTasks.length" :value="filteredPosition+1" :disabled="busy||recheck" :aria-label="lang==='en'?'Jump to task':'跳至任务'" @change="moveTo(filteredTasks[Number(($event.target as HTMLInputElement).value)-1]?.index??-1)"/><span>{{filteredPosition+1}} / {{filteredTasks.length}}</span></div><select v-model="filter" :disabled="busy||recheck" :aria-label="ui('任务筛选')" @change="changeFilter"><option value="all">{{ui('全部任务')}}</option><option value="unreviewed">{{t('unreviewed')}}</option><option value="completed">{{t('completed')}}</option><option value="flagged">{{t('pending')}}</option></select><select v-model.number="readingMode" @change="sourceHidden=false" :aria-label="label('阅读模式','Reading mode')"><option :value="0">{{label('标准','Standard')}}</option><option :value="1">{{label('沉浸阅读','Reading')}}</option><option :value="2">{{label('证据对照','Evidence')}}</option></select><span class="grow"></span><label class="compact-check"><input v-model="review.flag" type="checkbox" :disabled="busy||!canEditReview"/><Flag :size="14"/>{{t('flag')}}</label><button class="text-button workbench-expand-button" :aria-pressed="workbenchExpanded" :aria-label="ui(workbenchExpanded?'退出全屏':'全屏工作台')" :title="ui(workbenchExpanded?'退出全屏（Esc）':'工作台铺满浏览器窗口')" @click="workbenchExpanded=!workbenchExpanded"><Minimize2 v-if="workbenchExpanded" :size="17"/><Maximize2 v-else :size="17"/><span>{{workbenchExpanded?label('退出全屏','Exit full screen'):label('全屏','Full screen')}}</span></button><div v-if="workbenchExpanded" class="fullscreen-controls">
       <button class="icon-button" :aria-label="ui('管理书签')" :title="ui('管理书签')" @click="manageBookmarks()"><BookOpen :size="17"/></button>
       <button class="icon-button" :aria-label="ui(workspaceDark?'切换明亮工作区':'切换暗色工作区')" :title="ui(workspaceDark?'切换明亮工作区':'切换暗色工作区')" @click="setTheme(workspaceDark?'light':'dark')"><Sun v-if="workspaceDark" :size="17"/><Moon v-else :size="17"/></button>
      </div><button class="icon-button" :aria-label="ui('评分标准')" :title="ui('评分标准')" @click="standardsOpen=true"><CircleHelp :size="18"/></button></div>
      <div class="review-columns" :data-mode="readingMode" :style="{gridTemplateColumns:grid,'--leading':line,'--spacing':gap+'px'}" :class="{'source-hidden':sourceHidden}">
       <section v-show="!sourceHidden" class="reading-pane source-pane"><div class="pane-header"><span><FileText :size="16"/>{{t('read')}}</span><span v-if="task.specialty" class="muted">{{task.specialty}}</span></div><TranslationToolbar v-if="!reviewerOnly" :glossary="current.glossary" :project-id="selectedId" :task-id="task.id" scope="source" :text="sourceText" :record="task.translations?.source" :mode="translationModes.source" @mode="translationModes.source=$event" @translated="translated"/><div class="pane-scroll" :style="{fontSize:fontSize+'px'}"><CaseViewer :key="task.id"/><div class="material-block"><h3>{{t('question')}}</h3><div v-show="translationModes.source!=='chinese'" class="markdown question-text" v-html="htmlText(task.question)"></div><div v-if="translationModes.source!=='original'&&translatedText('source','question')" class="reading-translation"><span class="translation-caption">{{ui('中文译文')}}</span><div class="markdown question-text" v-html="htmlText(translatedText('source','question'))"></div></div></div><details v-for="key in ['context','reference_answer','evidence','references','instructions','rubric','conversation']" v-show="task[key]" :key="task.id+key" class="material-block source-detail" :open="key!=='reference_answer'"><summary>{{key==='reference_answer'?ui('查看参考答案'):fieldLabels[key]}}</summary><Conversation @annotate="turn" v-if="key==='conversation'&&task[key]" v-show="translationModes.source!=='chinese'" :text="task[key]"/><div v-else v-show="translationModes.source!=='chinese'" class="markdown" v-html="htmlText(task[key])"></div><div v-if="translationModes.source!=='original'&&translatedText('source',key)" class="reading-translation"><span class="translation-caption">{{ui('中文译文')}}</span><div class="markdown" v-html="htmlText(translatedText('source',key))"></div></div></details><div v-if="current.attachments.length" class="material-block"><h3>{{ui('附加材料')}}</h3><template v-for="img in current.attachments"><img v-if="/[.](png|jpe?g|webp)$/i.test(img.file)" :src="'/api/projects/'+selectedId+'/attachments/'+img.file" :alt="img.name" loading="lazy" style="width:100%;height:auto;border-radius:6px"/></template><a v-for="a in current.attachments" class="attachment-row"  :href="`/api/projects/${selectedId}/attachments/${a.file}`" target="_blank" rel="noopener"><FileText :size="14"/>{{a.name}}</a></div></div></section>
       <div v-if="!sourceHidden&&readingMode!==2" role="separator" tabindex="0" aria-orientation="vertical" class="splitter" @pointerdown="resize($event,0)" @keydown.left.prevent="adjust(0,widths[0]-2)" @keydown.right.prevent="adjust(0,widths[0]+2)" @dblclick="widths=[30,30];adjust(0,30)"></div>
       <section class="reading-pane answer-pane">
        <div class="pane-header">
         <span><BookOpen :size="16"/>{{t('response')}} {{task.response_b?'A / B':task.response_id||'R01'}}</span>
         <div class="font-tools">
          <button class="icon-button" :aria-label="ui(sourceHidden?'展开材料栏':'折叠材料栏')" :title="ui(sourceHidden?'展开材料栏':'折叠材料栏')" :aria-pressed="sourceHidden" @click="sourceHidden=!sourceHidden"><PanelLeftOpen v-if="sourceHidden" :size="16"/><PanelLeftClose v-else :size="16"/></button>
          <button v-if="task.response_b" class="icon-button compare-toggle" :aria-label="ui('并排对比回答')" :title="ui('并排对比回答')" :aria-pressed="compareAnswers" @click="compareAnswers=!compareAnswers"><Columns2 :size="16"/></button>
          <button class="icon-button" :aria-label="ui('搜索回答')" :title="ui('搜索回答')" :aria-expanded="searchOpen" @click="toggleSearch"><Search :size="16"/></button>
          <button :aria-label="ui('缩小字体')" @click="fontSize=Math.max(12,fontSize-1)">A−</button>
          <button :aria-label="ui('放大字体')" @click="fontSize=Math.min(24,fontSize+1)">A+</button>
          <button type="button" class="icon-button reading-settings-toggle" :aria-label="label('阅读设置与目录','Typography & contents')" :title="label('阅读设置与目录','Typography & contents')" :aria-pressed="readingSettingsOpen" aria-controls="answer-reading-settings" @click="readingSettingsOpen=!readingSettingsOpen"><SlidersHorizontal :size="16"/></button>
         </div>
        </div>
        <div v-show="readingSettingsOpen" id="answer-reading-settings" class="reading-settings">
         <label>{{label('行距','Line height')}}<input v-model.number="line" type="range" min="1.2" max="2.5" step=".1"/></label>
         <label>{{label('段距','Paragraph gap')}}<input v-model.number="gap" type="range" min="0" max="36"/></label>
         <select v-if="headings.length>2" :aria-label="label('目录','Contents')" @change="jumpToHeading">
          <option value="">{{label('目录','Contents')}}</option>
          <option v-for="(heading,index) in headings" :key="index" :value="heading">{{heading.slice(0,48)}}</option>
         </select>
        </div>
        <TranslationToolbar v-if="!reviewerOnly" :glossary="current.glossary" :project-id="selectedId" :task-id="task.id" scope="answer" :text="answerText" :record="task.translations?.answer" :mode="translationModes.answer" @mode="translationModes.answer=$event" @translated="translated"/>
        <div v-if="searchOpen" class="answer-search" role="search" :aria-label="ui('回答内搜索')">
         <input ref="searchInput" v-model="textSearch" :aria-label="ui('搜索回答中的文本')" :placeholder="ui('搜索回答中的文本…')" @keydown="searchShortcut"/>
         <span v-if="textSearch.trim()" role="status">{{hitPosition+1}} / {{hitCount}}</span>
         <button :disabled="!hitCount" :aria-label="ui('上一处匹配')" :title="ui('上一处匹配（Shift + Enter）')" @click="jumpHit(-1)"><ChevronLeft :size="15"/></button>
         <button :disabled="!hitCount" :aria-label="ui('下一处匹配')" :title="ui('下一处匹配（Enter）')" @click="jumpHit(1)"><ChevronRight :size="15"/></button>
         <button :aria-label="ui('关闭搜索')" :title="ui('关闭搜索')" @click="toggleSearch"><X :size="15"/></button>
        </div>
        <div class="pane-scroll" :style="{fontSize:fontSize+'px'}" @mouseup="captureSelection" @click="locateAnnotation" @keydown.enter="locateAnnotation">
         <details v-if="unresolved.length" class="verify"><summary>{{label('待核实引用与数字','Verify citations and numbers')}} · {{unresolved.length}}</summary>{{unresolved.join(' · ')}}</details>
         <div class="answer-body" :class="{'answer-compare':task.response_b&&compareAnswers}">
          <div v-for="item in (task.response_b?[{id:'A',field:'response'},{id:'B',field:'response_b'}]:[{id:'A',field:'response'}])" :key="item.id" class="answer-section">
           <div v-if="task.response_b" class="answer-label">{{ui('匿名回答 ')}}{{item.id}}</div>
           <template v-if="translationModes.answer==='bilingual'&&translatedText('answer',item.field)">
            <div v-for="(paragraph,index) in String(task[item.field]).split(/\n\s*\n/)" :key="index">
             <div class="markdown answer-text" :data-answer="item.id" :data-offset="paragraphOffset(task[item.field],index)" v-html="answerHtml(paragraph,item.id,paragraphOffset(task[item.field],index))"></div>
             <div class="reading-translation markdown" v-html="htmlText(translatedText('answer',item.field).split(/\n\s*\n/)[index]||'',true)"></div>
            </div>
           </template>
           <div v-else v-show="translationModes.answer!=='chinese'" class="markdown answer-text" :data-answer="item.id" v-html="answerHtml(task[item.field],item.id)"></div>
           <div v-if="translationModes.answer==='chinese'&&translatedText('answer',item.field)" class="reading-translation">
            <span class="translation-caption">{{ui('中文译文')}}</span><div class="markdown answer-text" v-html="htmlText(translatedText('answer',item.field),true)"></div>
           </div>
          </div>
         </div>
         <div v-if="review.annotations.length" id="annotation-list" class="annotations">
          <h3>{{ui('错误标注 · ')}}{{review.annotations.length}}</h3>
          <div v-for="(a,i) in review.annotations" :id="'annotation-'+a.id" :key="a.id" class="annotation-item" :class="{'annotation-active':activeAnnotationId===a.id,severe:a.severity==='严重'}">
           <span v-if="task.response_b" class="badge">{{ui('回答 ')}}{{a.answer||'A'}}</span><span class="badge">{{ui(a.type)}} · {{ui(a.severity)}}</span>
           <button class="text-button" @click="locate(a)">{{a.turn?'#'+a.turn:''}} {{a.text}}</button><blockquote v-if="a.source_quote">{{a.source_quote}}</blockquote><p>{{a.reason}}</p><small>{{a.evidence}}</small>
           <button v-if="canEditReview" class="text-button danger-text" :disabled="busy" @click="removeAnnotation(Number(i))">{{ui('移除')}}</button>
          </div>
         </div>
        </div>
        <div v-if="canEditReview||review.annotations.length" class="pane-footer annotation-footer">
         <a v-if="selectedText" v-for="link in current.bookmarks.filter((item:Obj)=>/^https?:/.test(item.url))" :href="link.url+(link.url.includes('?')?'&':'?')+'q='+encodeURIComponent(selectedText)" target="_blank" rel="noreferrer" @mousedown.prevent>{{link.name}}</a>
         <button v-if="selectedText&&canEditReview" class="primary" :disabled="busy" @mousedown.prevent @click="annotationOpen=true"><Highlighter :size="14"/>{{ui('标注所选文本')}}</button>
         <span v-else-if="canEditReview&&!review.annotations.length"><Highlighter :size="14"/>{{ui('选中文字添加标注')}}</span>
         <button v-if="review.annotations.length" class="text-button" @click="focusAnnotation()">{{review.annotations.length}}{{ui(' 条标注')}}<ChevronDown :size="14"/></button>
        </div>
       </section>
       <div v-if="!sourceHidden&&readingMode===0" role="separator" tabindex="0" aria-orientation="vertical" class="splitter" @pointerdown="resize($event,1)" @keydown.left.prevent="adjust(1,widths[1]+2)" @keydown.right.prevent="adjust(1,widths[1]-2)" @dblclick="widths=[30,30];adjust(0,30)"></div>
       <section class="reading-pane rating-pane"><div class="pane-header"><span><SlidersHorizontal :size="16"/>{{t('rating')}}</span><span class="badge" role="status">{{ui(saveState)||(review.status==='completed'?t('doneStatus'):t('draftStatus'))}}</span></div><div class="pane-scroll"><label v-if="review.flag" style="display:block;margin-bottom:14px">{{ui('待复核原因')}}<textarea id="flag-reason" v-model="review.flag_reason" :disabled="!canEditReview||busy" rows="2" maxlength="1000" :placeholder="ui('记录需要复查的疑点')"/></label><div v-if="recheck" class="recheck-banner">
        <h3>{{ui('正在编辑复核评价')}}</h3>
        <label for="recheck-opinion">{{t('opinion')}} <strong class="required">{{ui('必填')}}</strong></label>
        <textarea id="recheck-opinion" ref="recheckOpinionInput" v-model="opinion" :disabled="busy" :aria-invalid="!!recheckError" aria-required="true" rows="2" @input="recheckError=''"></textarea>
        <p v-if="recheckError" class="metric-step-error" role="alert">{{ui(recheckError)}}</p>
       </div><div v-else-if="task.frozen" class="notice">{{ui(current.reference_only&&!current.revealed_at?'参考评分已冻结，仅供质量检查。':'项目已揭盲，评分只读。')}}</div><div v-else-if="task.revised_review" class="notice">{{ui('当前为最新复核评价。')}}</div><div v-else-if="task.human_locked" class="notice">{{ui('原始评分已锁定。')}}</div><div v-if="!current.metrics.length" class="notice warning">{{ui('请先配置评价指标。')}}</div><details v-if="task.delphi?.length" class="wizard-notes"><summary>{{label('首轮匿名分布','Anonymous first-round distribution')}}</summary><p v-for="entry in task.delphi">{{entry.metric}} · <span v-for="count in entry.counts">{{count.value}} × {{count.n}}　</span></p></details><MetricWizard ref="wizard" v-model="review.ratings" :metrics="visibleMetrics(current.metrics,review.ratings,task.case_items)" :items="task.case_items" :task-key="task.id" :disabled="!canEditReview" :busy="busy" :language="lang" @complete="focusSubmit"/><div v-if="current.safety_enabled!==false" class="wizard-notes"><label>{{label('临床安全','Patient safety')}}<select v-model="review.harm" :disabled="!canEditReview"><option value="none">{{label('无明显临床危害','No apparent harm')}}</option><option value="potential">{{label('轻中度潜在风险','Mild or moderate risk')}}</option><option value="severe">{{label('严重或致命患者伤害风险','Severe or fatal harm')}}</option></select></label><textarea v-if="review.harm==='severe'" v-model="review.harm_reason" required :disabled="!canEditReview" :placeholder="label('危害说明（必填）','Explain harm (required)')"/></div><details v-if="canEditReview||review.notes" class="wizard-notes"><summary>{{t('notes')}}</summary><textarea v-model="review.notes" :disabled="!canEditReview" rows="3" :placeholder="label('补充说明（选填）','Optional comments')"></textarea></details>
       <div v-if="task.review?.status==='completed'" class="review-revision"><button v-if="!recheck&&!task.frozen" class="secondary" :disabled="busy" @click="startRecheck">{{ui('建立复核评价')}}</button><details v-if="task.revised_review"><summary>{{ui('查看原始评价')}}</summary><ReviewRecord :data="task.review" :metrics="current.metrics"/></details><details v-if="task.revisions?.length"><summary>{{ui('历史与复核 · ')}}{{task.revisions.length}}</summary><details v-for="(r,i) in task.revisions" :key="i"><summary>{{new Date(r.at).toLocaleString()}} · {{ui(r.kind==='recheck'?'复核':'历史评价')}}</summary><p v-if="r.review?.opinion">{{ui('复核意见：')}}{{r.review.opinion}}</p><ReviewRecord :data="r.review" :metrics="current.metrics" :human="i?task.revisions[Number(i)-1].review.ratings:undefined"/></details></details></div>
       <div v-if="current.mode!=='strict'&&!task.frozen" class="ai-section"><h3><Sparkles :size="16"/>{{current.mode==='independent'?label('AI 独立评价','Independent AI review'):label('AI 辅助','AI assistance')}}</h3><select v-if="current.mode==='assisted'" v-model="aiOp"><option value="evidence">{{ui('基于提供证据核查')}}</option><option value="explain">{{ui('解释医学文本')}}</option><option value="polish">{{ui('整理医生理由')}}</option><option value="extract">{{ui('提取建议评价规则')}}</option></select><label class="compact-check"><input v-model="consent" type="checkbox"/>{{ui('确认方案允许，并授权向已配置接口发送当前材料')}}</label><button class="secondary" :disabled="busy||!consent||recheck" @click="runAI"><Sparkles :size="14"/>{{ui('运行')}}{{current.mode==='independent'?label('并锁定原始医生评分',' and lock original human ratings'):''}}</button><div v-if="aiResult?.result?.claims"><div v-for="claim in aiResult.result.claims"><button class="text-button" @click="focusClaim(claim)">{{claim.verdict==='supported'?label('有据支持','Supported'):claim.verdict==='insufficient'?label('证据不足','Insufficient'):label('与材料不符','Contradicted')}} · {{claim.claim_text}}</button><p>{{claim.source_quote}} · {{claim.explanation}}</p><button v-if="claim.verdict!=='supported'&&canEditReview" @click="draftClaim(claim)">{{label('标注草稿','Draft annotation')}}</button></div></div><ReviewRecord v-else-if="aiResult" :comparison="aiResult.operation==='independent'?'AI':undefined" :data="aiResult.result" :metrics="current.metrics" :human="task.review?.ratings"/><details v-if="task.ai_records.length"><summary>{{ui('AI 记录 · ')}}{{task.ai_records.length}}</summary><details v-for="(r,i) in task.ai_records" :key="i"><summary>{{new Date(r.at).toLocaleString()}} · {{ui(r.operation==='independent'?'独立评价':r.operation==='translation'?'离线翻译':'辅助分析')}}</summary><ReviewRecord :comparison="r.operation==='independent'?'AI':undefined" :data="r.result" :metrics="current.metrics" :human="r.operation==='independent'?task.review?.ratings:undefined"/></details></details><div v-if="task.disagreement&&!task.disagreement_resolved" class="notice warning">{{ui('人机评价存在分歧，已进入结果复核。')}}</div></div>
       </div><div v-if="canEditReview||recheck" class="rating-footer"><button v-if="recheck" class="secondary" :disabled="busy" @click="cancelRecheck">{{ui('取消复核')}}</button><button v-else class="secondary" :disabled="busy||!canEditReview" @click="action(()=>saveReview())">{{t('draft')}}</button><button class="primary" :disabled="busy||!canEditReview||!current.metrics.length" @click="submit">{{recheck?t('recheck'):submitLabel}}<ArrowRight :size="16"/></button></div></section>
      </div><div class="workbench-bottom"><button class="text-button" v-if="!task.frozen&&rest" @click="rest=false;sessionSeconds=0">{{ui('已连续评审 45 分钟，建议休息 · 知道了')}}</button><span v-else-if="!task.frozen" :title="ui('前台评审时间，随评分保存')">{{ui('本题 ')}}{{duration}}{{estimate}}</span><span>{{ui('已完成 ')}}{{doneCount}} / {{taskList.length}}</span><button class="text-button" :disabled="busy||recheck||nextIndex<0" @click="moveTo(nextIndex)">{{t('skip')}}<ChevronRight :size="13"/></button></div></template>
</template>
</template>
<style scoped>
.splitter{cursor:col-resize;touch-action:none;background:var(--ws-border,var(--tint))}.splitter:hover,.splitter:focus{background:var(--accent)}
.review-columns[data-mode="1"] .rating-pane{display:none}.review-columns[data-mode="2"] .rating-pane{grid-column:1/-1;max-height:23vh}.review-columns[data-mode="2"]{grid-template-rows:minmax(0,1fr) auto}
.verify{border-bottom:1px dashed var(--ws-muted,var(--accent))}.review-columns :deep(.markdown p){line-height:var(--leading);margin-bottom:var(--spacing)}
@media(max-width:900px){.splitter{display:none}.review-columns{grid-template-columns:1fr!important}}

.hp-feature-mode:not(.workspace-dark) .splitter {
  background: var(--ws-input-border);
  border-inline: 1px solid var(--ws-scroll);
}
.hp-feature-mode:not(.workspace-dark) .splitter:is(:hover,:focus) {
  background: var(--accent);
  border-color: var(--accent);
  outline-color: var(--accent);
}
.hp-feature-mode:not(.workspace-dark) .verify {
  background: var(--ws-raised);
  border: 1px solid var(--ws-border);
  border-radius: 5px;
  padding: 5px 10px;
  color: var(--ws-detail);
}
.hp-feature-mode:not(.workspace-dark) .verify>summary { color: var(--ws-label); font-weight: 650; }
.hp-feature-mode:not(.workspace-dark) .verify[open] { border-color: var(--ws-input-border); }
</style>
