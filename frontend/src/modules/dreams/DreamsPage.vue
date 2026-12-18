<script setup lang="ts">
import { useCollection } from '../../collection/collection'
import ModulePage from '../../page/ModulePage.vue'
import { dreams } from './collection'

const store = useCollection(dreams)
</script>

<template>
  <ModulePage :stores="[store]" />
</template>
