<script setup lang="ts">
import CalibrationGate from '../CalibrationGate.vue'
import ProtocolRegistry from '../ProtocolRegistry.vue'
import StudyOptions from '../StudyOptions.vue'
import {Plus, ArrowRight, X, Check, ArrowUp, ArrowDown, Trash2, ChevronDown} from 'lucide-vue-next'
import {useWorkspace} from '../useWorkspace'
type Obj=Record<string,any>
const {lang, ui, t, current, taskList, presets, busy, filter, config, configDirty, templateChoice, clone, api, go, defaultErrorTypes, updateStudy, scaleRule, commonRule, schemeSummary, newScheme, changeScheme, useTemplate, addMetric, saveConfig, saveTemplate, reorder, changeMode}=useWorkspace()
// Localize editable display text while keeping the original field until it is edited.
function localizedField(row:Obj,key:string){
 return {
  get value(){return ui(row[key])},
  set value(value:string){row[key]=value}
 }
}
function parentScheme(m:Obj){
 return config.value.find(p=>p.id===m.condition?.parent)?.scheme
}
</script>
<template>
<template v-if="current">
<CalibrationGate/><ProtocolRegistry :key="current.id"/>
<fieldset :disabled="current.locked" class="config-fieldset">
       <div class="section-heading scale-heading"><h2>{{ui('当前量表 · ')}}{{config.length}}{{ui(' 项')}}</h2>
        <button v-if="!current.locked&&configDirty" class="secondary" :disabled="busy" @click="saveConfig()">{{ui('保存修改')}}</button></div>
       <details v-if="!current.locked" class="flow-details"><summary>{{ui('模板与指标库')}}</summary>
       <div class="config-toolbar"><label>{{t('template')}}<select v-model="templateChoice"><option value="clinical">{{ui('临床医学问答')}}</option><option value="evidence">{{ui('医学文献与证据评价')}}</option><option value="advice">{{ui('临床诊疗建议')}}</option><option v-for="(_,n) in presets.custom_templates" :value="n">{{n}}</option></select></label><button class="secondary" @click="useTemplate">{{ui('应用模板')}}</button><button class="text-button" @click="saveTemplate">{{ui('保存为我的模板')}}</button></div>
      <div class="metric-library"><strong>{{ui('内置指标库')}}</strong><button v-for="m in presets.metrics" :class="{chosen:config.some(c=>c.id===m.id)}" @click="config.some(c=>c.id===m.id)?config=config.filter(c=>c.id!==m.id):config.push(clone(m))"><Check v-if="config.some(c=>c.id===m.id)" :size="12"/><Plus v-else :size="12"/>{{ui(m.name)}}</button></div>
       </details>
       <p v-if="commonRule" class="scale-rule">{{ui('全部指标')}}{{commonRule}}</p>
       <div class="scale-list" :class="{'scale-uniform':commonRule}">
      <details v-for="(m,i) in config" :key="m.id" class="scale-item">
        <summary><span class="scale-number">{{String(i+1).padStart(2,'0')}}</span><strong>{{ui(m.name||'未命名指标')}}</strong>
         <span>{{schemeSummary(m.scheme)}}</span>
         <span v-if="!commonRule" class="scale-rule-detail">{{scaleRule(m)}}</span>
         <ChevronDown class="scale-toggle" :size="16" aria-hidden="true"/></summary>
        <div class="metric-editor">
         <details v-if="i>0" class="flow-details">
          <summary>{{lang==='en'?'Display condition (skip logic)':'显示条件（条件跳题）'}}{{m.condition?.parent?' · '+ui(config.find(p=>p.id===m.condition.parent)?.name||m.condition.parent):''}}</summary>
          <div class="form-grid three">
           <label>{{lang==='en'?'Parent metric':'前置指标'}}
            <select :value="m.condition?.parent||''" @change="m.condition=($event.target as HTMLSelectElement).value?{parent:($event.target as HTMLSelectElement).value,op:'eq',value:''}:null">
             <option value="">{{lang==='en'?'Always show':'始终显示'}}</option>
             <option v-for="parent in config.slice(0,i)" :key="parent.id" :value="parent.id">{{ui(parent.name)}}</option>
            </select>
           </label>
           <template v-if="m.condition">
            <label>{{lang==='en'?'Operator':'条件'}}
             <select v-model="m.condition.op">
              <option value="eq">{{lang==='en'?'Equals (=)':'等于 (=)'}}</option>
              <option value="ne">{{lang==='en'?'Not equal (≠)':'不等于 (≠)'}}</option>
             </select>
            </label>
            <label v-if="parentScheme(m)?.kind==='numeric'">{{lang==='en'?'Trigger score':'触发数值'}}
             <input type="number" v-model.number="m.condition.value" :min="parentScheme(m)?.min" :max="parentScheme(m)?.max" :step="parentScheme(m)?.step" :placeholder="lang==='en'?'Numeric value':'数值'"/>
            </label>
            <label v-else>{{lang==='en'?'Trigger option':'触发选项'}}
             <select v-model="m.condition.value" :disabled="!parentScheme(m)?.options?.length">
              <option value="">{{lang==='en'?'Select option':'选择选项'}}</option>
              <option v-for="o in parentScheme(m)?.options" :key="o.value" :value="o.value">{{ui(o.label)}}</option>
             </select>
            </label>
           </template>
          </div>
         </details>
         <div class="metric-title-row"><span class="metric-index">{{String(i+1).padStart(2,'0')}}</span><input v-model="localizedField(m,'name').value" :aria-label="ui('指标名称 ')+(i+1)"/><span class="metric-en">{{m.name_en}}</span><button class="icon-button" :aria-label="ui('上移指标')" :disabled="i===0" @click="reorder(i,-1)"><ArrowUp :size="15"/></button><button class="icon-button" :aria-label="ui('下移指标')" :disabled="i===config.length-1" @click="reorder(i,1)"><ArrowDown :size="15"/></button><button class="icon-button danger-text" :aria-label="ui('删除指标')" @click="config.splice(i,1)"><Trash2 :size="16"/></button></div><label class="definition-input">{{ui('定义')}}<textarea v-model="localizedField(m,'definition').value" rows="2"/></label><div class="form-grid"><label>{{ui('评分类型')}}<select v-model="m.scheme.kind" @change="changeScheme(m)"><option value="level">{{ui('等级评分（3 / 4 / 5 / 7 级）')}}</option><option value="binary">{{ui('是 / 否判断')}}</option><option value="category">{{ui('多类别判断')}}</option><option value="numeric">{{ui('数值评分')}}</option><option value="ab">{{ui('A/B 偏好')}}</option><option value="rubric">{{ui('条目式 Rubric（多选满足项）')}}</option><option value="multi">{{ui('多选错误分类')}}</option><option value="custom">{{ui('自定义选项')}}</option></select></label><label>{{ui('分数方向')}}<select v-model="m.scheme.direction"><option value="higher">{{ui('越高越好')}}</option><option value="lower">{{ui('越低越好')}}</option><option value="neutral">{{ui('类别无方向')}}</option></select></label></div><div v-if="m.scheme.kind==='level'" class="button-row"><span>{{ui('快捷设置：')}}</span><button v-for="n in [3,4,5,7]" class="secondary" @click="m.scheme=newScheme('level',n)">{{n}}{{ui(' 级')}}</button></div><div v-if="m.scheme.kind==='numeric'" class="form-grid three"><label>{{ui('最小值')}}<input v-model.number="m.scheme.min" type="number"/></label><label>{{ui('最大值')}}<input v-model.number="m.scheme.max" type="number"/></label><label>{{ui('步长')}}<input v-model.number="m.scheme.step" type="number" min="0.001" step="any"/></label></div><details v-else class="scheme-options"><summary>{{ui('评分选项与权重 · ')}}{{m.scheme.options.length}}{{ui(' 项')}}</summary><div v-for="(o,j) in m.scheme.options" class="option-editor"><input v-model="localizedField(o,'label').value" :aria-label="ui('选项显示名称')" :placeholder="ui('显示名称')"/><input v-model="o.value" :aria-label="ui('选项实际值')" :placeholder="ui('实际值')"/><input v-model="localizedField(o,'description').value" :aria-label="ui('选项含义')" :placeholder="ui('详细含义')"/><input v-if="m.scheme.kind==='rubric'" v-model.number="o.weight" type="number" :aria-label="ui('条目权重')" :placeholder="ui('权重')"/><label><input v-model="o.reason_required" type="checkbox"/>{{ui('必填理由')}}</label><button class="icon-button" :aria-label="ui('删除选项')" @click="m.scheme.options.splice(j,1)"><X :size="14"/></button></div><button class="text-button" @click="m.scheme.options.push({label:'新选项',value:'option_'+Date.now(),description:'',weight:1})"><Plus :size="14"/>{{ui('添加选项')}}</button></details><div class="checkbox-row"><label><input v-model="m.required" type="checkbox"/>{{ui('必填')}}</label><label><input v-model="m.reason_required" type="checkbox"/>{{ui('总是填写理由')}}</label><label><input v-model="m.low_reason" type="checkbox"/>{{ui('低分 / 风险判断需理由')}}</label><label><input v-model="m.scheme.allow_na" type="checkbox"/>{{ui('允许不适用')}}</label><label><input v-model="m.scheme.allow_unknown" type="checkbox"/>{{ui('允许无法判断')}}</label></div>
         <label class="compact-check"><input type="checkbox" v-model="m.case_specific"/>{{lang==='en'?'Case-specific dynamic checklist (one rubric per case)':'病例专属动态核查（一题一 Rubric）'}}</label>
         <p class="muted" style="margin-top:6px">{{lang==='en'?'Enter per-case checklist items in the imported rubric column, e.g. "Checklist item(+3); Contraindication(-2)" or a JSON array.':'在导入表 rubric 列填写每道病例的核查点，如「核查要点(+3); 禁忌扣分(-2)」或 JSON 数组。'}}</p>
        </div>
      </details>
       </div>
       <button v-if="!current.locked" class="add-metric" @click="addMetric"><Plus :size="18"/>{{ui('添加自定义指标')}}</button>
       <label><input type="checkbox" v-model="current.safety_enabled" @change="configDirty=true"/>{{ui('临床安全红线评估')}}</label>
      </fieldset>
      <details class="form-panel flow-details"><summary>{{ui('评价模式 · ')}}{{t(current.mode==='strict'?'strict':current.mode==='assisted'?'assisted':'independent')}}</summary><label>{{ui('项目评价模式')}}<select :disabled="!!current.assignment||!!current.revealed_at" :value="current.mode" @change="changeMode"><option value="strict">{{ui('严格独立盲评（默认，不发送材料）')}}</option><option value="assisted">{{ui('AI 辅助评审（需研究方案允许）')}}</option><option value="independent">{{ui('人机独立评价（医生提交后锁定原始评分）')}}</option></select></label><p v-if="current.mode!=='strict'" class="muted" style="margin-top:12px;margin-bottom:0">{{ui('结果独立保存，不覆盖人工评分。')}}</p></details>
      <details class="form-panel flow-details"><summary>{{ui('项目阅读与标注')}}</summary>
       <StudyOptions :key="current.id" :project="current" :api="api" :defaults="defaultErrorTypes" @update="updateStudy"/>
      </details>
      <div class="config-save-bar">
       <span>{{ui(configDirty?'有未保存的修改':current.locked?'已锁定评分规则':'')}}</span>
       <button class="primary" v-if="!taskList.length" :disabled="busy" @click="configDirty?saveConfig(true):go('import')">{{ui(configDirty?'保存并导入材料':'前往导入材料')}}</button>
       <button class="primary" v-else :disabled="busy" @click="current.locked?go('workbench'):saveConfig(true)">{{ui(current.locked?'进入工作台':'确认量表并开始盲评')}}<ArrowRight :size="16"/></button>
      </div>
</template>
</template>
