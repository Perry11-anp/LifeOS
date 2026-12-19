<script setup lang="ts">
import { useCollection } from '../../collection/collection'
import ModulePage from '../../page/ModulePage.vue'
import { skills } from './collection'
</script>

<template>
  <ModulePage :stores="[useCollection(skills)]" />
</template>
