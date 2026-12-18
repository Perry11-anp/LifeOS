<script setup lang="ts">
import { useCollection } from '../../collection/collection'
import ModulePage from '../../page/ModulePage.vue'
import { contacts, projects } from './collection'
</script>

<template>
  <ModulePage :stores="[useCollection(projects), useCollection(contacts)]" />
</template>
