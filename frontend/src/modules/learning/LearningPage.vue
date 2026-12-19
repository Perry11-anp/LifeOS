<script setup lang="ts">
import { useCollection } from '../../collection/collection'
import ModulePage from '../../page/ModulePage.vue'
import { directions, resources } from './collection'
</script>

<template>
  <ModulePage :stores="[useCollection(directions), useCollection(resources)]" />
</template>
