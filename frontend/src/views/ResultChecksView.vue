<script setup lang="ts">
import {ArrowRight} from 'lucide-vue-next'
import {useWorkspace} from '../useWorkspace'
type Obj=Record<string,any>
const {ui, current, taskList, busy, action, go, locateTask, pendingChecks, refreshChecks}=useWorkspace()
</script>
<template>
<template v-if="current">
      <div v-if="taskList.length" class="section-heading"><h2>{{pendingChecks.length?pendingChecks.length+' 条待检查':'检查通过'}}</h2><button class="secondary" :disabled="busy" @click="action(refreshChecks)">{{ui('刷新检查')}}</button></div><div v-if="!pendingChecks.length" class="empty-state"><h2 v-if="!taskList.length">{{ui('尚未导入任务')}}</h2><button v-if="!taskList.length&&!current.assignment" class="secondary" @click="go('import')">{{ui('前往导入材料')}}</button><button v-else-if="taskList.length" class="secondary" @click="go(current.assignment?'research':'export')">{{current.assignment?'回传评分':'报告与成果导出'}}</button></div><div v-for="r in pendingChecks" class="check-row"><div><strong>{{r.sample_id}} / {{r.response_id}}</strong><p>{{r.question}}</p><p v-if="r.flag_reason">{{ui('复核原因 · ')}}{{r.flag_reason}}</p><span v-for="issue in r.issues" class="issue-label">{{issue}}</span></div><button class="secondary" :disabled="busy" @click="locateTask(r.id)">{{ui('进入工作台')}}<ArrowRight :size="15"/></button></div>
</template>
</template>
