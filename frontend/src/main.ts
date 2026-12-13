import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHashHistory } from 'vue-router'
import App from './App.vue'
import './style.css'
import './ui-refinements.css'
import './review-checklist.css'
import './study-flow.css'
const router = createRouter({history:createWebHashHistory(),routes:[{path:'/:page?',component:App}]})
createApp(App).use(createPinia()).use(router).mount('#app')
