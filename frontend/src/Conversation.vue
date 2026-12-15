<script setup lang="ts">
import {computed} from 'vue'
const emit=defineEmits<{annotate:[text:string,turn:number]}>()
const props=defineProps<{text:string}>()
const messages=computed(()=>{
 try{
  const d=JSON.parse(props.text)
  if(Array.isArray(d)&&d.length&&d.every(m=>m&&m.role&&typeof m.content==='string'))return d
 }catch{}
 const lines=props.text.trim().split(/\n(?=(?:assistant|user|system|患者|医生|用户|助手)[：:])/i)
 const matches=lines.map(line=>line.match(/^(assistant|user|system|患者|医生|用户|助手)[：:]([\s\S]*)$/i))
 if(!matches.every(Boolean))return []
 return matches.map(m=>({role:m![1],content:m![2]}))
})
</script>
<template>
 <div v-if="messages.length"><div v-for="(m,index) in messages" class="message" :class="{right:/^(assistant|助手|医生)$/i.test(m.role)}"><strong>{{Number(index)+1}} · {{m.role}} <button v-if="/^(assistant|助手|医生)$/i.test(m.role)" @mousedown.prevent @click="emit('annotate',String($event.view?.getSelection()||m.content),Number(index)+1)">＋</button></strong>{{m.content}}</div></div>
 <div v-else style="white-space:pre-wrap">{{text}}</div>
</template>
<style scoped>
.message{margin:10px 8% 10px 0;padding:12px 15px;border-radius:4px 16px 16px;background:rgba(140,155,165,.14);white-space:pre-wrap;overflow-wrap:anywhere;line-height:1.6}
.right{margin:10px 0 10px 8%;border-radius:16px 4px 16px 16px;background:rgba(37,99,235,.15)}strong{display:block;font-size:.8em;margin-bottom:4px}
</style>
