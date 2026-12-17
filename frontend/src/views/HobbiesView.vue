<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import AddButton from '../components/AddButton.vue'
import AppIcon from '../components/AppIcon.vue'
import DeleteRecordButton from '../components/DeleteRecordButton.vue'
import CloudWorkImage from '../components/CloudWorkImage.vue'
import LibraryActions from '../components/LibraryActions.vue'
import MoveRecordForm from '../components/MoveRecordForm.vue'
import RowActions from '../components/RowActions.vue'
import { encodeImage, moveHobbyEntry, readHobbies, saveCollection, saveHobbyEntry, useLibraryRecords } from '../library'
import type { Collection, HobbyEntry } from '../library'
import { cloudMode } from '../transport'

const route = useRoute()
const router = useRouter()
const { data, loadingError, error, saving, load, submit } = useLibraryRecords(readHobbies)
const hobby = computed(() => data.value?.hobbies.find((item) => String(item.id) === route.query.hobby))
const entries = computed(() => data.value?.entries.filter((item) => item.hobbyId === hobby.value?.id) ?? [])
const otherEntries = computed(() => data.value?.entries.filter((item) => item.hobbyId !== hobby.value?.id)
  .map((item) => ({ id: item.id, label: `${item.name} · ${data.value?.hobbies.find(({ id }) => id === item.hobbyId)?.name ?? ''}` })) ?? [])
const entryColumns = [
  { kind: 'activity', label: '活动' },
  { kind: 'work', label: '作品' },
] as const
const hobbyForm = ref<Omit<Collection, 'id'> & { id?: number }>()
const entryForm = ref<Omit<HobbyEntry, 'id' | 'rating'> & { id?: number; rating: number | string; image?: File }>()

watch(() => route.query.hobby, () => {
  hobbyForm.value = undefined
  entryForm.value = undefined
})

function openHobby(item?: Collection) {
  hobbyForm.value = { id: item?.id, name: item?.name ?? '', description: item?.description ?? '' }
  error.value = ''
}

function openEntry(item?: HobbyEntry) {
  if (!hobby.value) return
  entryForm.value = {
    id: item?.id, hobbyId: hobby.value.id, name: item?.name ?? '', kind: item?.kind ?? 'activity',
    date: item?.date ?? data.value?.today ?? '', notes: item?.notes ?? '', location: item?.location ?? '',
    rating: item?.rating ?? '', attachmentId: item?.attachmentId ?? null,
  }
  error.value = ''
}

function pickImage(event: Event) {
  if (entryForm.value) entryForm.value.image = (event.target as HTMLInputElement).files?.[0]
}

function submitHobby() {
  const form = hobbyForm.value
  if (!form) return
  void submit(async () => {
    const { id, ...values } = form
    const item = await saveCollection('hobbies', values, id)
    hobbyForm.value = undefined
    await router.replace({ name: 'hobbies', query: { hobby: item.id } })
  })
}

function submitEntry() {
  const form = entryForm.value
  if (!form) return
  void submit(async () => {
    const { id, attachmentId, image, rating, ...values } = form
    const entry = await saveHobbyEntry({
      ...values, rating: rating === '' ? null : Number(rating),
      image: image ? await encodeImage(image) : undefined,
    }, id)
    entryForm.value = undefined
    if (entry.hobbyId !== hobby.value?.id) await router.replace({ name: 'hobbies', query: { hobby: entry.hobbyId } })
  })
}

function moveEntry(id: number) {
  const hobbyId = hobby.value?.id
  if (!hobbyId) return
  void submit(async () => { await moveHobbyEntry(id, hobbyId) })
}

async function hobbyDeleted(id: number) {
  if (hobby.value?.id === id) await router.replace({ name: 'hobbies' })
  await load()
}

function entryDeleted(id: number) {
  if (entryForm.value?.id === id) entryForm.value = undefined
  void load()
}

function pictureDeleted(id: number) {
  if (entryForm.value?.attachmentId === id) entryForm.value.attachmentId = null
  void load()
}
</script>

<template>
  <header class="page-header"><h1>兴趣爱好</h1></header>
  <div v-if="loadingError" class="load-error">
    <p class="error-message" role="alert">{{ loadingError }}</p>
    <button class="secondary-button" type="button" @click="load">重新加载</button>
  </div>
  <p v-else-if="!data" class="loading" role="status">正在读取爱好记录…</p>
  <div v-if="data" class="planning-view">
    <section class="panel planning-panel" aria-label="爱好档案">
      <div class="planning-header">
        <h2>爱好档案</h2>
        <AddButton label="新建爱好" @click="openHobby()" />
      </div>
      <ul v-if="data.hobbies.length" class="planning-menu">
        <li v-for="item in data.hobbies" :key="item.id">
          <RouterLink :to="{ name: 'hobbies', query: { hobby: item.id } }" :aria-current="item.id === hobby?.id ? 'true' : undefined">
            {{ item.name }}
          </RouterLink>
        </li>
      </ul>
      <p v-else-if="!hobbyForm" class="planning-empty">创建一个爱好，保存相关活动与作品。</p>
      <form v-if="hobbyForm" class="planning-form planning-subsection" @submit.prevent="submitHobby">
        <label>爱好名称<input v-model="hobbyForm.name" maxlength="200" required /></label>
        <label class="planning-wide">爱好说明<textarea v-model="hobbyForm.description" rows="2" maxlength="2000" /></label>
        <div class="planning-wide planning-actions">
          <button class="primary-button" type="submit" :disabled="saving">保存爱好</button>
          <button class="secondary-button" type="button" @click="hobbyForm = undefined">取消</button>
        </div>
      </form>
    </section>
    <section v-if="hobby" class="panel planning-panel" aria-label="爱好详情">
      <div class="planning-header">
        <h2>{{ hobby.name }}</h2>
        <div class="planning-actions">
          <button class="secondary-button" type="button" @click="openHobby(hobby)">编辑爱好</button>
          <DeleteRecordButton
            :key="hobby.id" resource="hobbies" :id="hobby.id" label="删除爱好" :name="hobby.name" :disabled="saving"
            details="此爱好下的活动、作品和图片也会删除。已安排的行动会保留在首页的对应日期，归为临时事项。"
            @deleted="hobbyDeleted(hobby.id)"
          />
          <AddButton label="添加活动或作品" @click="openEntry()" />
        </div>
      </div>
      <p v-if="hobby.description" class="planning-empty">{{ hobby.description }}</p>
      <MoveRecordForm
        v-if="!entryForm" :key="hobby.id" label="其他爱好的活动或作品" button="移入现有活动或作品"
        :choices="otherEntries" :saving="saving" @move="moveEntry"
      />
      <form v-if="entryForm" class="planning-form planning-subsection" @submit.prevent="submitEntry">
        <label>活动或作品名称<input v-model="entryForm.name" maxlength="200" required /></label>
        <label>所属爱好
          <select v-model="entryForm.hobbyId" :disabled="saving">
            <option v-for="item in data.hobbies" :key="item.id" :value="item.id">{{ item.name }}</option>
          </select>
        </label>
        <div class="entry-field">
          <label for="hobby-entry-kind">记录类型</label>
          <select id="hobby-entry-kind" v-model="entryForm.kind"><option value="activity">活动</option><option value="work">作品</option></select>
        </div>
        <label>记录日期<input v-model="entryForm.date" type="date" required /></label>
        <label>地点<input v-model="entryForm.location" maxlength="200" /></label>
        <label>评分（1 至 10 分）<input v-model.number="entryForm.rating" type="number" min="1" max="10" step="1" /></label>
        <label>作品图片<input type="file" accept="image/png,image/jpeg,image/webp" @change="pickImage" /></label>
        <DeleteRecordButton
          v-if="entryForm.attachmentId" resource="attachments" :id="entryForm.attachmentId" label="删除作品图片"
          :disabled="saving" details="活动或作品记录会保留。" @deleted="pictureDeleted(entryForm.attachmentId)"
        />
        <label class="planning-wide">记录与感受<textarea v-model="entryForm.notes" rows="4" maxlength="8000" /></label>
        <div class="planning-wide planning-actions">
          <button class="primary-button" type="submit" :disabled="saving">保存活动或作品</button>
          <button class="secondary-button" type="button" @click="entryForm = undefined">取消</button>
        </div>
      </form>
      <div v-if="entries.length" class="record-board" aria-label="活动与作品看板" role="group">
        <section v-for="column in entryColumns" :key="column.kind" class="record-board-column" :aria-label="column.label">
          <h3>{{ column.label }}</h3>
          <p v-if="!entries.some((entry) => entry.kind === column.kind)" class="planning-meta">暂无记录</p>
          <article v-for="entry in entries.filter((item) => item.kind === column.kind)" :key="entry.id" class="planning-subsection hover-row">
            <div class="planning-header">
              <h4>{{ entry.name }}</h4>
              <RowActions label="爱好记录操作">
                <button
                  class="icon-button" type="button" aria-label="编辑记录" data-tooltip="编辑记录" @click="openEntry(entry)"
                ><AppIcon name="edit" /></button>
                <DeleteRecordButton
                  resource="hobby-entries" :id="entry.id" label="删除爱好记录" :name="entry.name" :disabled="saving"
                  :details="entry.attachmentId ? '随记录一起删除作品图片。' : undefined" @deleted="entryDeleted(entry.id)"
                />
              </RowActions>
            </div>
            <p class="planning-meta">
              {{ entry.kind === 'work' ? '作品' : '活动' }} · <time :datetime="entry.date">{{ entry.date }}</time>
              <span v-if="entry.location"> · {{ entry.location }}</span><span v-if="entry.rating"> · {{ entry.rating }}/10 分</span>
            </p>
            <p v-if="entry.notes" class="entry-notes">{{ entry.notes }}</p>
            <CloudWorkImage v-if="cloudMode && entry.attachmentId" :key="entry.attachmentId" :attachment-id="entry.attachmentId" :name="entry.name" />
            <a v-else-if="entry.attachmentId" class="work-image" :href="`/api/attachments/${entry.attachmentId}`" target="_blank" rel="noopener">
              <img :src="`/api/attachments/${entry.attachmentId}`" :alt="entry.name" loading="lazy" />
            </a>
            <DeleteRecordButton
              v-if="entry.attachmentId && entryForm?.id !== entry.id" :key="entry.attachmentId" resource="attachments"
              :id="entry.attachmentId" label="删除作品图片" :disabled="saving"
              details="随图片关联的活动或作品记录仍可查看。" @deleted="pictureDeleted(entry.attachmentId)"
            />
          </article>
        </section>
      </div>
      <LibraryActions
        :key="hobby.id" :today="data.today" :source="{ kind: 'hobby', hobbyId: hobby.id }"
        :actions="data.actions.filter((action) => action.hobbyId === hobby?.id)" label="安排下次活动" @updated="load"
      />
    </section>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
  </div>
</template>

<style scoped>
.entry-field { display: grid; gap: 8px; }
.entry-notes { margin-top: 8px; white-space: pre-wrap; overflow-wrap: anywhere; }
.work-image { display: inline-block; margin-top: var(--space-3); max-width: 100%; }
.work-image img { display: block; max-width: 100%; max-height: 330px; border-radius: var(--radius-control); }
</style>
