<script setup lang="ts">
import { computed } from 'vue'
import TagLabel from '../../ui/TagLabel.vue'
import { fieldValue } from '../collection'
import type { CollectionStore, Field, Row } from '../collection'
import RecordCard from '../RecordCard.vue'

// Records in columns by the database's grouping field, a select whose options or choices are the columns; the field
// itself is left off the cards. Choices can be many, such as the months of a year, so only those in use show.
const props = defineProps<{ store: CollectionStore; rows: Row[]; fields: Field[] }>()
const group = computed(() => props.store.collection.fields.find((field) => field.key === props.store.collection.group) as Field)
const cardFields = computed(() => props.fields.filter((field) => field.key !== group.value.key))
const columns = computed(() => (group.value.options ?? group.value.choices?.(props.rows[0]) ?? []).map((option) => ({
  option: { color: 'gray' as const, ...option },
  cards: props.rows.filter((row) => fieldValue(group.value, row) === option.value),
})).filter(({ cards }) => group.value.options || cards.length))
</script>

<template>
  <div class="board">
    <section v-for="{ option, cards } in columns" :key="option.value" class="board-column">
      <h3 class="board-heading">
        <TagLabel :color="option.color">{{ option.label }}</TagLabel>
        <span class="board-count">{{ cards.length }}<span class="sr-only"> 个{{ store.collection.noun }}</span></span>
      </h3>
      <ul class="board-cards">
        <RecordCard v-for="row in cards" :key="row.id" :store="store" :row="row" :fields="cardFields" />
      </ul>
    </section>
  </div>
</template>

<style scoped>
.board {
  position: relative;
  display: flex;
  gap: var(--space-4);
  margin-top: var(--space-4);
  padding-bottom: var(--space-2);
  overflow-x: auto;
}

.board-column {
  flex: 0 0 min(280px, 85%);
  min-width: 0;
}

.board-heading {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  margin-bottom: var(--space-2);
  font-size: var(--text-small);
  font-weight: 400;
}

.board-count {
  color: var(--muted);
  font-variant-numeric: tabular-nums;
}

.board-cards {
  display: grid;
  gap: var(--space-2);
  padding: 0;
  list-style: none;
}
</style>
