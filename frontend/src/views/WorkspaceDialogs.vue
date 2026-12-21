<script setup lang="ts">
import {ArrowRight, X, CheckCircle2} from 'lucide-vue-next'
import {useWorkspace} from '../useWorkspace'
import {computed} from 'vue'
type Obj=Record<string,any>
const {lang,evidenceQuote,ui, t, reviewerOnly, current, taskList, busy, toast, error, standardsOpen, modal, newForm, completionOpen, selectedText, annotation, annotationOpen, pairwise, dialog, dialogText, closeDialog, dialogValid, go, errorTypes, submit, createProject, startDemo, addAnnotation}=useWorkspace()
const annotationType=computed({
 get:()=>ui(annotation.value.type),
 set:(value:string)=>{annotation.value.type=lang.value==='en'?(errorTypes.value.find(type=>ui(type)===value)??value):value}
})
</script>
<template>
<template v-if="current">
  <Transition name="toast"><div v-if="toast" class="toast-message" role="status"><CheckCircle2 :size="17"/>{{ui(toast)}}</div></Transition>
  <div v-if="modal" class="modal-backdrop" @click.self="modal=false"><form class="modal" role="dialog" aria-modal="true" :aria-label="t('newProject')" @submit.prevent="createProject"><div class="section-heading"><h2>{{t('newProject')}}</h2><button type="button" class="icon-button" :aria-label="t('cancel')" @click="modal=false"><X :size="20"/></button></div><label>{{t('name')}} *<input v-model="newForm.name" required maxlength="200" autofocus :placeholder="ui('例如：临床问答质量评价')"/></label><label>{{t('description')}}<textarea v-model="newForm.description" rows="3" :placeholder="ui('记录研究目的与评审说明…')"/></label><label>{{t('reviewer')}}<input v-model="newForm.reviewer_id" maxlength="80" required/></label><label>{{t('template')}}<select v-model="newForm.template"><option value="clinical">{{ui('临床医学问答')}}</option><option value="evidence">{{ui('医学文献与证据评价')}}</option><option value="advice">{{ui('临床诊疗建议')}}</option></select></label><div class="modal-footer"><button class="secondary" type="button" @click="modal=false">{{t('cancel')}}</button><button class="primary" :disabled="busy||!newForm.name.trim()||!newForm.reviewer_id.trim()">{{t('create')}}<ArrowRight :size="16"/></button></div>
    <div class="demo-choices"><span>{{ui('加载示例项目')}}</span>
     <button type="button" v-for="[kind,label] in [['starter','完整盲评练习'],['smart_ckd','Nature Medicine 盲评'],['llm_dx_rct','JAMA 诊断 RCT'],['clinical','临床问答'],['evidence','文献证据'],['pairwise','A/B 对比']]" class="text-button" :disabled="busy" @click="startDemo(kind)">{{ui(label)}}</button>
    </div></form></div>
  <aside v-if="completionOpen" class="notice completion-summary" :aria-label="ui('完成摘要')">
   <CheckCircle2 :size="24"/><div><div role="status"><h2>{{ui('已完成全部 ')}}{{taskList.length}}{{ui(' 条评价')}}</h2></div>
   <div class="completion-actions"><button class="primary" @click="completionOpen=false;go(current?.assignment?'research':reviewerOnly?'checklist':'export')">{{ui(current?.assignment?'回传评分':reviewerOnly?'查看清单':'报告与成果导出')}}</button><button class="secondary" @click="completionOpen=false">{{ui('继续查看评价')}}</button></div></div>
   <button class="icon-button completion-close" :aria-label="ui('关闭完成摘要')" @click="completionOpen=false"><X :size="19"/></button>
  </aside>
  <div v-if="dialog" class="modal-backdrop" @click.self="closeDialog()">
   <form class="modal" role="dialog" aria-modal="true" aria-labelledby="workflow-dialog-title" @submit.prevent="dialogValid&&closeDialog(dialogText)">
    <div class="section-heading"><h2 id="workflow-dialog-title">{{ui(dialog.title)}}</h2><button type="button" class="icon-button" :aria-label="ui('关闭')" @click="closeDialog()"><X :size="19"/></button></div>
    <p class="muted dialog-copy">{{ui(dialog.message)}}</p>
    <p v-if="dialog.expected!==undefined" class="dialog-project">{{dialog.expected}}</p>
    <label v-if="dialog.inputLabel">{{ui(dialog.inputLabel)}}<input v-model="dialogText" autofocus required autocomplete="off"/></label>
    <div class="modal-footer"><button type="button" class="secondary" @click="closeDialog()">{{ui('取消')}}</button><button class="primary" :disabled="!dialogValid">{{ui(dialog.confirmLabel)}}</button></div>
   </form>
  </div>
  <div v-if="standardsOpen" class="modal-backdrop" @click.self="standardsOpen=false"><section class="modal" role="dialog" aria-modal="true" :aria-label="ui('当前评分标准')"><div class="section-heading"><h2>{{ui('当前评分标准 · v')}}{{current?.version}}</h2><button class="icon-button" :aria-label="ui('关闭评分标准')" @click="standardsOpen=false"><X :size="19"/></button></div><details class="standard-detail"><summary>{{ui('键盘快捷键')}}<small>{{ui(' F 待复核 · ? 帮助 · / 搜索 · [ ] 视图 · Ctrl+Z/Y 撤销/重做')}}</small></summary><p>{{ui('1–9 选择评分；N 不适用；U 无法判断；Enter 输入理由或进入下一指标；Shift + Enter 换行；Ctrl + Enter 检查并提交；Alt + ←/→ 在筛选结果中切换任务；Esc 退出全屏。')}}</p></details><div v-for="m in current?.metrics" class="standard-detail"><h3>{{ui(m.name)}}</h3><p>{{ui(m.definition)}}</p><ul><li v-for="o in m.scheme.options">{{ui(o.label)}} · {{ui(o.description||String(o.value))}}</li></ul></div></section></div>
  <div v-if="annotationOpen" class="modal-backdrop" @click.self="annotationOpen=false"><form class="modal" role="dialog" aria-modal="true" :aria-label="ui('添加错误标注')" @submit.prevent="addAnnotation"><div class="section-heading"><h2>{{ui('添加错误标注')}}</h2><button class="icon-button" type="button" :aria-label="ui('关闭标注')" @click="annotationOpen=false"><X :size="19"/></button></div><blockquote>{{selectedText}}</blockquote><blockquote v-if="evidenceQuote">{{evidenceQuote}} <button type="button" @click="evidenceQuote=''">×</button></blockquote><label>{{ui('错误类型')}}<input v-model="annotationType" list="error-types"/><datalist id="error-types"><option v-for="v in errorTypes" :value="ui(v)">{{ui(v)}}</option></datalist></label><label>{{ui('严重程度')}}<select v-model="annotation.severity"><option value="一般">{{ui('一般')}}</option><option value="轻度">{{ui('轻度')}}</option><option value="严重">{{ui('严重')}}</option></select></label><label>{{ui('判断理由')}}<textarea v-model="annotation.reason" rows="3" required/></label><label>{{ui('参考证据或修正建议')}}<textarea v-model="annotation.evidence" rows="2"/></label><button class="primary">{{ui('保存标注')}}</button></form></div>
</template>
</template>
