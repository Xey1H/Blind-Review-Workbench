<script setup lang="ts">
import ModelServices from '../ModelServices.vue'
import SoftwareUpdate from '../SoftwareUpdate.vue'
import {CheckCircle2, CircleHelp, LoaderCircle} from 'lucide-vue-next'
import {useWorkspace} from '../useWorkspace'
type Obj=Record<string,any>
const {ui, lang, t, page, reviewerOnly, busy, error, build, ask, settings, connectionState, connectionMessage, connectionPending, api, action, saveSettings, testConnection, clearConnectionResult, providerChanged}=useWorkspace()
</script>
<template>
     <section class="page-heading"><h1>{{reviewerOnly?ui('软件更新'):t('settings')}}</h1></section>
     <a v-if="!reviewerOnly" class="text-button" href="/api/diagnostics" download>{{lang==='en'?'Export redacted diagnostics':'导出脱敏诊断日志'}}</a>
     <ModelServices v-if="!reviewerOnly"/><SoftwareUpdate v-if="build.portable" :build="build" :ask="ask"/>
     <details v-if="!reviewerOnly" class="form-panel narrow flow-details">
      <summary>{{ui('模型 API')}}</summary>
      <p class="muted">{{lang==='en'?'Default single-endpoint compatibility settings':'默认单接口兼容配置'}}</p>
      <fieldset :disabled="connectionPending" @input="clearConnectionResult" @change="clearConnectionResult"><div class="form-grid"><label>{{lang==='en'?'Provider':'服务商'}}<select v-model="settings.provider" @change="providerChanged"><option v-for="p in ['DeepSeek','通义千问','OpenAI','Ollama','Custom']" :value="p">{{ui(p)}}</option></select></label><label>{{lang==='en'?'Model name':'模型名称'}}<input v-model="settings.model"/></label><label class="span2">Base URL<input v-model="settings.base_url" placeholder="https://example.com/v1"/><small>{{ui('填写至 /v1（如服务商要求），不包含 /chat/completions。')}}</small></label><label class="span2">API Key<input v-model="settings.api_key" type="password" autocomplete="new-password" :placeholder="ui(settings.has_key?'留空沿用已保存的密钥':'输入 API Key')"/></label></div>
      <details class="flow-details"><summary>{{lang==='en'?'Advanced settings':'高级参数'}}</summary>
       <div class="form-grid"><label>{{lang==='en'?'Timeout (s)':'超时时间（秒）'}}<input v-model.number="settings.timeout" type="number" min="1" max="300"/></label><label>{{lang==='en'?'Temperature':'采样温度'}}<input v-model.number="settings.temperature" type="number" min="0" max="2" step="0.1"/></label></div>
      </details></fieldset><div class="button-row"><button class="primary" :disabled="busy||connectionPending" @click="clearConnectionResult();action(()=>saveSettings())">{{t('save')}}</button><button class="secondary" :disabled="busy||connectionPending" @click="testConnection"><LoaderCircle v-if="connectionPending" class="spin" :size="16"/>{{ui(connectionPending?'测试中…':'测试连接')}}</button></div><div v-if="connectionMessage" :class="['api-connection-result',{failed:connectionState==='error'}]" :role="connectionState==='error'?'alert':'status'"><CircleHelp v-if="connectionState==='error'" :size="17"/><CheckCircle2 v-else-if="connectionState==='success'" :size="17"/><LoaderCircle v-else class="spin" :size="17"/><span>{{ui(connectionMessage)}}</span></div></details>
</template>
