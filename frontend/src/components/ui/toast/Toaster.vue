<script setup lang="ts">
import { ToastProvider } from 'reka-ui'
import { t } from '@/i18n'
import { toasts } from './toast'
import ToastList from './ToastList.vue'
</script>

<!-- Shows what toast() says, centred under the top bar. One of these stands in App.vue. -->
<template>
  <ToastProvider :toast-manager="toasts" :limit="1" :label="t('common.notice')" swipe-direction="up"><ToastList /></ToastProvider>
</template>
