<script setup lang="ts">
import { computed, ref, useTemplateRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import DeleteRecordButton from '../components/DeleteRecordButton.vue'
import LibraryActions from '../components/LibraryActions.vue'
import MoveRecordForm from '../components/MoveRecordForm.vue'
import TaskProgress from '../components/TaskProgress.vue'
import { moveLearningResource, readLearning, resourceKinds, resourceStates, saveCollection, saveResource, useLibraryRecords } from '../library'
import type { Collection, LearningResource } from '../library'
import { focusInitialDashboardRecord } from '../home-source'

const route = useRoute()
const router = useRouter()
const resourceHeading = useTemplateRef<HTMLElement>('resource-heading')
focusInitialDashboardRecord(() => resourceHeading.value)
const { data, loadingError, error, saving, load, submit } = useLibraryRecords(readLearning)
const resource = computed(() => data.value?.resources.find((item) => String(item.id) === route.query.resource))
const direction = computed(() => data.value?.directions.find((item) =>
  resource.value ? item.id === resource.value.directionId : String(item.id) === route.query.direction,
))
const resources = computed(() => data.value?.resources.filter((item) => item.directionId === direction.value?.id) ?? [])
const progressResources = computed(() => direction.value ? resources.value : data.value?.resources ?? [])
const completedResources = computed(() => progressResources.value.filter((item) => item.status === 'completed').length)
const otherResources = computed(() => data.value?.resources.filter((item) => item.directionId !== direction.value?.id)
  .map((item) => ({ id: item.id, label: `${item.name} · ${data.value?.directions.find(({ id }) => id === item.directionId)?.name ?? ''}` })) ?? [])
const directionForm = ref<Omit<Collection, 'id'> & { id?: number }>()
const resourceForm = ref<Omit<LearningResource, 'id'> & { id?: number }>()

watch(() => route.query, () => {
  directionForm.value = undefined
  resourceForm.value = undefined
})

function openDirection(item?: Collection) {
  directionForm.value = { id: item?.id, name: item?.name ?? '', description: item?.description ?? '' }
  error.value = ''
}

function openResource(item?: LearningResource) {
  if (!direction.value) return
  resourceForm.value = {
    id: item?.id, directionId: direction.value.id, name: item?.name ?? '', kind: item?.kind ?? 'book',
    status: item?.status ?? 'planned', notes: item?.notes ?? '', application: item?.application ?? '',
  }
  error.value = ''
}

function submitDirection() {
  const form = directionForm.value
  if (!form) return
  void submit(async () => {
    const { id, ...values } = form
    const item = await saveCollection('learning-directions', values, id)
    directionForm.value = undefined
    await router.replace({ name: 'learning', query: { direction: item.id } })
  })
}

function submitResource() {
  const form = resourceForm.value
  if (!form) return
  void submit(async () => {
    const { id, ...values } = form
    const item = await saveResource(values, id)
    resourceForm.value = undefined
    await router.replace({ name: 'learning', query: { resource: item.id } })
  })
}

function moveResource(id: number) {
  const directionId = direction.value?.id
  if (!directionId) return
  void submit(async () => {
    await moveLearningResource(id, directionId)
    await router.replace({ name: 'learning', query: { resource: id } })
  })
}

async function directionDeleted(id: number) {
  if (direction.value?.id === id) await router.replace({ name: 'learning' })
  await load()
}

async function resourceDeleted(id: number, directionId: number) {
  if (resource.value?.id === id) await router.replace({ name: 'learning', query: { direction: directionId } })
  await load()
}
</script>

<template>
  <header class="page-header"><h1>终身学习</h1></header>
  <div v-if="loadingError" class="load-error">
    <p class="error-message" role="alert">{{ loadingError }}</p>
    <button class="secondary-button" type="button" @click="load">重新加载</button>
  </div>
  <p v-else-if="!data" class="loading" role="status">正在读取学习资料…</p>
  <div v-if="data" class="planning-view">
    <section class="panel planning-panel" aria-label="学习方向">
      <div class="planning-header">
        <h2>学习方向</h2>
        <button class="primary-button" type="button" @click="openDirection()">新建学习方向</button>
      </div>
      <ul v-if="data.directions.length" class="planning-menu">
        <li v-for="item in data.directions" :key="item.id">
          <RouterLink :to="{ name: 'learning', query: { direction: item.id } }" :aria-current="item.id === direction?.id ? 'true' : undefined">
            {{ item.name }}
          </RouterLink>
        </li>
      </ul>
      <p v-else-if="!directionForm" class="planning-empty">创建学习方向后，可以在名下保存资料和笔记。</p>
      <TaskProgress
        v-if="!direction && data.directions.length" label="全部学习资料完成进度"
        :completed="completedResources" :total="progressResources.length" unit="份" empty="还没有学习资料。"
      />
      <form v-if="directionForm" class="planning-form planning-subsection" @submit.prevent="submitDirection">
        <label>方向名称<input v-model="directionForm.name" maxlength="200" required /></label>
        <label class="planning-wide">方向说明<textarea v-model="directionForm.description" rows="2" maxlength="2000" /></label>
        <div class="planning-wide planning-actions">
          <button class="primary-button" type="submit" :disabled="saving">保存学习方向</button>
          <button class="secondary-button" type="button" @click="directionForm = undefined">取消</button>
        </div>
      </form>
    </section>
    <section v-if="direction" class="panel planning-panel" aria-label="方向详情">
      <div class="planning-header">
        <h2>{{ direction.name }}</h2>
        <div class="planning-actions">
          <button class="secondary-button" type="button" @click="openDirection(direction)">编辑方向</button>
          <DeleteRecordButton
            :key="direction.id" resource="learning-directions" :id="direction.id" label="删除学习方向" :name="direction.name" :disabled="saving"
            details="此方向下的学习资料也会删除。已安排的学习行动会保留在首页的对应日期，归为临时事项。"
            @deleted="directionDeleted(direction.id)"
          />
          <button class="primary-button" type="button" @click="openResource()">添加资料</button>
        </div>
      </div>
      <p v-if="direction.description" class="planning-empty">{{ direction.description }}</p>
      <TaskProgress
        label="本方向学习资料完成进度" :completed="completedResources" :total="resources.length"
        unit="份" empty="此方向还没有学习资料。"
      />
      <MoveRecordForm
        v-if="!resourceForm" :key="direction.id" label="其他方向的资料" button="移入现有资料"
        :choices="otherResources" :saving="saving" @move="moveResource"
      />
      <div v-if="resources.length" class="record-board" aria-label="学习资料看板" role="group">
        <section v-for="(label, status) in resourceStates" :key="status" class="record-board-column" :aria-label="label">
          <h3>{{ label }}</h3>
          <p v-if="!resources.some((item) => item.status === status)" class="planning-meta">暂无资料</p>
          <ul v-else class="planning-menu">
            <li v-for="item in resources.filter((resource) => resource.status === status)" :key="item.id">
              <RouterLink :to="{ name: 'learning', query: { resource: item.id } }" :aria-current="item.id === resource?.id ? 'true' : undefined">
                {{ item.name }} <span class="planning-meta">{{ resourceKinds[item.kind] }}</span>
              </RouterLink>
            </li>
          </ul>
        </section>
      </div>
      <form v-if="resourceForm" class="planning-form planning-subsection" @submit.prevent="submitResource">
          <label>资料名称<input v-model="resourceForm.name" maxlength="200" required /></label>
          <label>所属学习方向
            <select v-model="resourceForm.directionId" :disabled="saving">
              <option v-for="item in data.directions" :key="item.id" :value="item.id">{{ item.name }}</option>
            </select>
          </label>
          <label>资料类型<select v-model="resourceForm.kind"><option v-for="(label, key) in resourceKinds" :key="key" :value="key">{{ label }}</option></select></label>
          <label>学习状态<select v-model="resourceForm.status"><option v-for="(label, key) in resourceStates" :key="key" :value="key">{{ label }}</option></select></label>
          <label class="planning-wide">学习笔记<textarea v-model="resourceForm.notes" rows="4" maxlength="8000" /></label>
          <label class="planning-wide">应用与成果<textarea v-model="resourceForm.application" rows="3" maxlength="8000" /></label>
          <div class="planning-wide planning-actions">
            <button class="primary-button" type="submit" :disabled="saving">保存资料</button>
            <button class="secondary-button" type="button" @click="resourceForm = undefined">取消</button>
          </div>
      </form>
      <article v-if="resource && !resourceForm" class="planning-subsection">
        <div class="planning-header">
          <h3 ref="resource-heading" tabindex="-1">{{ resource.name }}</h3>
          <div class="planning-actions">
            <button class="secondary-button" type="button" @click="openResource(resource)">编辑资料</button>
            <DeleteRecordButton
              :key="resource.id" resource="learning-resources" :id="resource.id" label="删除学习资料" :name="resource.name" :disabled="saving"
              details="已安排的学习行动会保留在首页的对应日期，归为临时事项。"
              @deleted="resourceDeleted(resource.id, resource.directionId)"
            />
          </div>
        </div>
        <dl class="planning-facts">
          <dt>学习状态</dt><dd>{{ resourceStates[resource.status] }}</dd>
          <template v-if="resource.notes"><dt>学习笔记</dt><dd>{{ resource.notes }}</dd></template>
          <template v-if="resource.application"><dt>应用与成果</dt><dd>{{ resource.application }}</dd></template>
        </dl>
        <LibraryActions
          :key="resource.id" :today="data.today" :source="{ kind: 'learning', resourceId: resource.id }"
          :actions="data.actions.filter((action) => action.resourceId === resource?.id)"
          label="安排学习行动" @updated="load"
        />
      </article>
    </section>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>
