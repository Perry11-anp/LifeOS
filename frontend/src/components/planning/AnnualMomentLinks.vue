<script setup lang="ts">
import { computed, ref } from 'vue'
import { RouterLink } from 'vue-router'
import AppIcon from '../AppIcon.vue'
import { readMoments, setMomentGoal, useLibraryRecords } from '../../library'
import type { AnnualGoal } from '../../planning'

const props = defineProps<{ goal: Pick<AnnualGoal, 'id' | 'completed'> }>()
const { data, loadingError, error, saving, load, submit } = useLibraryRecords(readMoments)
const selectedMomentId = ref<number | null>(null)
const linkedMoments = computed(() => data.value?.moments.filter((record) => record.goalId === props.goal.id) ?? [])
const choices = computed(() => data.value?.moments.filter((record) => record.goalId !== props.goal.id) ?? [])

function updateLink(id: number, goalId: number | null) {
  void submit(async () => {
    await setMomentGoal(id, goalId)
    selectedMomentId.value = null
  })
}
</script>

<template>
  <section v-if="goal.completed || linkedMoments.length || loadingError" class="planning-subsection" aria-label="关联重要时刻">
    <h3>关联重要时刻</h3>
    <p v-if="loadingError" class="error-message" role="alert">{{ loadingError }}</p>
    <button v-if="loadingError" type="button" class="secondary-button" @click="load">重新加载重要时刻</button>
    <ul v-if="linkedMoments.length" class="planning-action-list">
      <li v-for="record in linkedMoments" :key="record.id" class="planning-header">
        <RouterLink class="link-action" :to="{ name: 'moments', query: { year: record.year, moment: record.id } }">
          {{ record.title }} · {{ record.year }} 年<AppIcon name="chevronRight" />
        </RouterLink>
        <button
          type="button" class="icon-button row-icon" :aria-label="'解除关联：' + record.title" data-tooltip="解除关联"
          :disabled="saving" @click="updateLink(record.id, null)"
        ><AppIcon name="linkOff" /></button>
      </li>
    </ul>
    <template v-if="goal.completed">
      <form
        v-if="choices.length" class="planning-form"
        @submit.prevent="selectedMomentId !== null && updateLink(selectedMomentId, goal.id)"
      >
        <label>
          已有重要时刻
          <select v-model="selectedMomentId" :disabled="saving" required>
            <option :value="null" disabled>选择重要时刻</option>
            <option v-for="record in choices" :key="record.id" :value="record.id">
              {{ record.year }} 年 · {{ record.title }}{{ record.goalId ? `（当前目标：${data?.goals.find((item) => item.id === record.goalId)?.title}）` : '' }}
            </option>
          </select>
        </label>
        <div class="planning-actions">
          <button class="secondary-button" type="submit" :disabled="saving || selectedMomentId === null">保存时刻关联</button>
        </div>
      </form>
      <RouterLink class="link-action" :to="{ name: 'moments', query: { goal: goal.id } }">
        记录为重要时刻<AppIcon name="chevronRight" />
      </RouterLink>
    </template>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </section>
</template>
