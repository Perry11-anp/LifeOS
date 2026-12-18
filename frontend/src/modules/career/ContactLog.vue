<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { request } from '../../api'
import ActionLinkPicker from '../../components/ActionLinkPicker.vue'
import AppIcon from '../../components/AppIcon.vue'
import MoveRecordForm from '../../components/MoveRecordForm.vue'
import type { Communication } from '../../career'
import type { CollectionStore, Row } from '../../collection/collection'
import { saveRecord } from '../../planning'
import AppMenu from '../../ui/AppMenu.vue'
import { confirmDanger } from '../../ui/confirm'
import { useChange } from '../../ui/focus'
import { career, talksOf } from './collection'
import type { ContactRow } from './collection'

// A contact's conversations, newest first. Recording one completes the follow-up it answers (the one opened from
// the home page, else the one due) and can schedule the next.
const props = defineProps<{ store: CollectionStore; row: Row }>()
const route = useRoute()
const contact = computed(() => props.row as ContactRow)
const form = ref<{ id?: number; date: string; notes: string; nextDate: string; actionId?: number }>()
const shown = computed(() => [...form.value && !form.value.id ? [undefined] : [], ...talksOf(contact.value.id)])
const others = computed(() => career.value?.communications
  .filter((talk) => talk.contactId !== contact.value.id && talk.actionId === null)
  .map((talk) => ({
    id: talk.id,
    label: `${talk.date} · ${career.value?.contacts.find(({ id }) => id === talk.contactId)?.name} · ${talk.notes.slice(0, 45)}`,
  })) ?? [])
const { busy, error, run } = useChange(() => props.store.load())
const save = (change: object, id?: number) => run(async () => {
  await saveRecord('/api/career-communications', change, id)
  form.value = undefined
})

function edit(talk?: Communication) {
  const { actionId, nextDate } = contact.value
  const today = career.value?.today ?? ''
  const due = nextDate && nextDate <= today ? actionId ?? undefined : undefined
  form.value = {
    id: talk?.id, date: talk?.date ?? today, notes: talk?.notes ?? '', nextDate: '',
    actionId: talk ? undefined : Number(route.query.action) || due,
  }
}

function submit({ id, date, notes, nextDate, actionId }: NonNullable<typeof form.value>) {
  void save(id ? { date, notes } : { date, notes, contactId: contact.value.id, actionId, nextDate: nextDate || undefined }, id)
}

function byFrequency(draft: NonNullable<typeof form.value>) {
  const date = new Date(`${draft.date}T00:00:00Z`)
  date.setUTCDate(date.getUTCDate() + (contact.value.frequency ?? 0))
  if (draft.date) draft.nextDate = date.toISOString().slice(0, 10)
}

const menu = (talk: Communication) => [
  { label: '更正沟通', run: () => edit(talk) },
  {
    label: '删除沟通', danger: true,
    run: () => void run(() => confirmDanger({
      title: `删除 ${talk.date} 的沟通？`, details: [talk.actionId ? '已完成的跟进事项会保留。' : '删除后无法恢复。'], action: '删除沟通',
      run: () => request(`/api/career-communications/${talk.id}`, '删除失败，请重试。', { method: 'DELETE' }, true),
    })),
  },
]
</script>

<template>
  <div class="property-editor">
    <button v-if="!form" class="primary-button" type="button" @click="edit()"><AppIcon name="plus" />记录沟通</button>
    <ul v-if="shown.length" class="property-list">
      <li v-for="talk in shown" :key="talk?.id ?? 'new'">
        <form v-if="form && form.id === talk?.id" class="planning-form" aria-label="沟通记录" @submit.prevent="submit(form)">
          <label>沟通日期<input v-model="form.date" type="date" required /></label>
          <label v-if="!form.id">安排下次跟进<input v-model="form.nextDate" type="date" /></label>
          <label class="planning-wide">沟通要点<textarea v-model="form.notes" rows="3" maxlength="2000" required /></label>
          <p v-if="form.actionId" class="planning-meta planning-wide">保存时将完成所关联的跟进事项。</p>
          <div class="planning-actions planning-wide">
            <button class="primary-button" type="submit" :disabled="busy">保存沟通</button>
            <button v-if="contact.frequency && !form.id" class="secondary-button" type="button" @click="byFrequency(form)">
              按频率填写下次日期
            </button>
            <button class="secondary-button" type="button" @click="form = undefined">取消</button>
          </div>
        </form>
        <template v-else-if="talk">
          <span class="property-item">
            <time class="property-meta" :datetime="talk.date">{{ talk.date }}</time>
            <span class="contact-notes">{{ talk.notes }}</span>
          </span>
          <span class="row-menu"><AppMenu :label="`${talk.date} 沟通的更多操作`" :items="menu(talk)" /></span>
        </template>
      </li>
    </ul>
    <p v-else class="property-meta">还没有沟通记录。</p>
    <p v-if="error" class="error-message" role="alert">{{ error }}</p>
    <MoveRecordForm
      v-if="!form" label="其他联系人的独立沟通" button="移入现有沟通" :choices="others" :saving="busy"
      @move="(id) => save({ contactId: contact.id }, id)"
    />
    <ActionLinkPicker
      :source="{ kind: 'contact', sourceId: contact.id }" :linked-action-id="contact.actionId"
      :allow-link="!contact.actionId" :disabled="busy" pending-only @updated="store.load()"
    />
  </div>
</template>

<style scoped>
.contact-notes {
  padding-block: var(--space-1);
  white-space: pre-wrap;
}
</style>
