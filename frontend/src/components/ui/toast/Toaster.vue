<script setup lang="ts">
import { ToastProvider } from 'reka-ui'
import { toasts } from './toast'
import ToastList from './ToastList.vue'
</script>

<!-- Shows what toast() says, centred under the top bar. One of these stands in App.vue. -->
<template>
  <ToastProvider :toast-manager="toasts" :limit="1" swipe-direction="up"><ToastList /></ToastProvider>
</template>
