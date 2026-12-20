<script setup lang="ts">
import {ArrowRight, FolderOpen, X, CircleHelp, LoaderCircle} from 'lucide-vue-next'
import HomeDashboard from './HomeDashboard.vue'
import TeamReview from './TeamReview.vue'
import ProjectLibrary from './ProjectLibrary.vue'
import SoftwareUpdate from './SoftwareUpdate.vue'
import ProjectSettings from './ProjectSettings.vue'
import ReportCenter from './ReportCenter.vue'
import ReviewChecklist from './ReviewChecklist.vue'
import {createWorkspace} from './useWorkspace'
import WorkspaceDialogs from './views/WorkspaceDialogs.vue'
import ResultChecksView from './views/ResultChecksView.vue'
import BlindWorkbench from './views/BlindWorkbench.vue'
import ScaleConfigView from './views/ScaleConfigView.vue'
import ImportView from './views/ImportView.vue'
import GlobalSettingsView from './views/GlobalSettingsView.vue'
type Obj=Record<string,any>
const {route, lang, ui, t, page, reviewerOnly, projects, current, taskList, selectedId, loading, busy, error, modal, workbenchExpanded, reportOptions, ask, config, settings, api, action, go, showReport, locateTask, pendingChecks, refreshProjects, openProject, deleteProject, startDemo, openManagedProject, refreshManager, projectChanged}=createWorkspace()

</script>

<template>
 <div :class="['app-shell',{'homepage-route':page==='projects'}]">

  <div class="main-shell">
   <div v-if="error" class="error-banner" role="alert"><CircleHelp :size="18"/><span>{{ui(error)}}</span><button class="icon-button" :aria-label="ui('关闭错误')" @click="error=''"><X :size="16"/></button></div>
   <HomeDashboard :reviewer-only="reviewerOnly" :class="{'workbench-expanded':page==='workbench'&&workbenchExpanded}" :view="page" :function-label="reviewerOnly&&page==='settings'?ui('软件更新'):t(page)"  :projects="projects" :current="current" :busy="busy" :language="lang" @open="openProject" @new="modal=true" @demo="startDemo" @navigate="go" @back="go(['library','settings'].includes(page)?'projects':current?'project':'projects')" @home="go('projects')" @delete="deleteProject" @refresh="action(refreshProjects)" @language="lang=lang==='zh'?'en':'zh'" @error="error=$event" @bookmarks-change="(pid:string,links:Obj[],seq:number)=>{if(current?.id===pid)Object.assign(current,{bookmarks:links,revision_seq:seq})}">
   <template #default="{workspaceDark,setTheme,manageBookmarks}">
   <div v-if="loading" class="loading-state"><LoaderCircle class="spin"/>{{t('loading')}}</div>
   <main v-else :class="['content','feature-content',{'workbench-content':page==='workbench'}]">
    <template v-if="page==='library'">
     <div class="page-heading"><h1>{{t('library')}}</h1></div>
     <ProjectLibrary :ask="ask" :reviewer-only="reviewerOnly" @refresh="refreshManager" @open="openManagedProject"/>
    </template>
    <template v-else-if="page==='settings'">
     <GlobalSettingsView/>
    </template>
    <div v-else-if="!current" class="empty-state"><FolderOpen :size="38"/><h2>{{t('noProject')}}</h2><button class="primary" @click="go('projects')">{{t('projects')}}<ArrowRight :size="16"/></button></div>
    <template v-else>
     <div v-if="!['workbench','checklist'].includes(page)" class="page-heading"><h1>{{page==='research' && current.assignment?ui('回传评分'):t(page)}}</h1></div>
     <ProjectSettings v-if="page==='project-settings'" :key="selectedId" :project="current" :tasks="taskList" :ask="ask" :api="api" @updated="projectChanged" @open="openManagedProject"/>
     <TeamReview v-if="page==='research'" :key="selectedId" :project="current" :tasks="taskList" :ask="ask" @refresh="refreshManager" @navigate="go"/>
     <ReportCenter v-if="page==='export'&&!reviewerOnly" :key="selectedId" :project="current" :tasks="taskList" :ask="ask" :initial="reportOptions" :pending="pendingChecks.length" @refresh="refreshManager" @navigate="go"/>


     <template v-if="page==='import'&&!current.assignment">
     <ImportView/>
     </template>

     <template v-if="page==='config'">
     <ScaleConfigView/>
     </template>

     <template v-if="page==='workbench'">
     <BlindWorkbench :workspace-dark="workspaceDark" :set-theme="setTheme" :manage-bookmarks="manageBookmarks"/>
     </template>

     <ReviewChecklist v-if="page==='checklist'" :key="selectedId" :project-id="selectedId" :reviewer-only="reviewerOnly" @report="showReport" @import="go('import')" @locate="locateTask"/>
     <template v-if="page==='checks'">
     <ResultChecksView/>
     </template>
    </template>
   </main>
   </template>
   </HomeDashboard>
  </div>
     <WorkspaceDialogs/>
 </div>
</template>
