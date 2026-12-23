<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { Action } from '@/api'
import ActionRow from '@/components/ActionRow.vue'
import AddMenu from '@/components/AddMenu.vue'
import MasterDetail from '@/components/MasterDetail.vue'
import { practiceDraft, practiceFrom } from '@/components/practice-form'
import type { PracticeDraft } from '@/components/practice-form'
import PracticeEditor from '@/components/PracticeEditor.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button, TextLink } from '@/components/ui/button'
import { FormDialog } from '@/components/ui/dialog'
import { EmptyState } from '@/components/ui/empty-state'
import { Facts } from '@/components/ui/facts'
import { Field } from '@/components/ui/field'
import { Input } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { TaskProgress } from '@/components/ui/progress'
import { Row, RowActions, RowList } from '@/components/ui/row'
import { confirmDelete } from '@/composables/delete'
import { isCompact } from '@/composables/media'
import { drop, put, useForm, useRecords, watchRecords } from '@/composables/records'
import { t } from '@/i18n'
import { formatMinutes } from '@/i18n/format'
import { newId, recordKey, sameRecord } from '@/new-records'
import { monthGoalLink, readPractice, savePlannedAction, saveSkill } from '@/planning'
import type { Skill } from '@/planning'

const route = useRoute()
const router = useRouter()
const records = useRecords(readPractice)
const { data, loadError, load, apply } = records

function queryId(name: string) {
  const value = Number(route.query[name])
  return Number.isSafeInteger(value) && value !== 0 ? value : undefined
}
const linkedAction = computed(() => data.value?.actions.find((action) => sameRecord(action.id, queryId('action'))))
// A month goal of the annual plan sent the user here to plan a practice for it.
const linkedMonth = computed(() => queryId('month'))

const chosen = computed(() => data.value?.skills.find(({ id }) => sameRecord(id, linkedAction.value?.skillId ?? queryId('skill'))))
// Beside the list there is always a skill to look at; alone on a narrow screen the list comes first.
const skill = computed(() => chosen.value ?? (isCompact.value ? undefined : data.value?.skills[0]))

function practices(skillId?: number) {
  const actions = data.value?.actions.filter((action) => action.skillId === skillId) ?? []
  const recorded = actions.filter((action) => action.result)
    .sort((first, second) => second.result!.practicedOn.localeCompare(first.result!.practicedOn) || Math.abs(second.id) - Math.abs(first.id))
  const planned = actions.filter((action) => !action.result)
    .sort((first, second) => first.date.localeCompare(second.date) || Math.abs(first.id) - Math.abs(second.id))
  return { total: actions.length, planned, recorded, minutes: recorded.reduce((sum, { result }) => sum + result!.minutes, 0) }
}
const current = computed(() => practices(skill.value?.id))
const last = computed(() => current.value.recorded.find(({ result }) => result?.feedback || result?.nextStep)?.result)

const skillForm = useForm<{ id?: number; name: string }>()
const editor = useForm<PracticeDraft>()
watchRecords(['skill', 'action'], () => {
  skillForm.close()
  editor.close()
})

function openSkill(item?: Skill) {
  skillForm.open({ id: item?.id, name: item?.name ?? '' })
}

function openEditor(mode: PracticeDraft['mode'], { action, monthGoalId }: { action?: Action; monthGoalId?: number } = {}) {
  const { today, skills } = data.value!
  editor.open(practiceDraft(mode, { today, action, monthGoalId, skillId: (skill.value ?? skills[0]!).id, year: queryId('year') }))
}

async function submitSkill() {
  const { id: existing, name } = skillForm.draft!
  const id = existing ?? newId()
  const values = { name: name.trim() }
  void skillForm.send(() => apply(() => saveSkill(values, id), ({ skills }) => put(skills, { id, ...values })))
  await router.replace({ name: 'practice', query: { ...route.query, skill: id, action: undefined } })
  await nextTick() // Another skill in the address closes the forms.
  if (!existing) openLinked()
}

async function removeSkill(item: Skill, anchor: HTMLElement) {
  const { total } = practices(item.id)
  if (!await confirmDelete({
    name: item.name, description: t('practice.deleteSkillNote'), anchor, record: { resource: 'skills', id: item.id },
    details: total ? [t('practice.count', { n: total })] : undefined,
  })) return
  if (chosen.value?.id === item.id) await router.replace({ name: 'practice' })
  await load(({ skills }) => drop(skills, item.id))
}

function submitPractice() {
  const existing = editor.draft!.action
  const values = practiceFrom(editor.draft!)
  const id = existing?.id ?? newId()
  const { kind, ...changes } = values
  void editor.send(() => apply(() => savePlannedAction(existing ? changes : { kind, ...changes }, id), ({ actions }) => put(actions, {
    id, ...values, completed: existing?.completed ?? Boolean(values.result), scheduled: existing ? existing.scheduled : !values.result,
  })))
  void router.replace({ name: 'practice', query: { ...route.query, skill: values.skillId, action: id } })
}

// Links that come to plan or record something open the form; without a skill they first ask for one.
function openLinked() {
  const { record } = route.query
  const mode = record === 'new' ? 'record' : linkedMonth.value && !linkedAction.value ? 'schedule' : undefined
  if (!data.value || !mode || editor.draft || skillForm.draft) return
  if (!data.value.skills.length) {
    openSkill()
    return
  }
  openEditor(mode, { monthGoalId: linkedMonth.value })
  if (record) void router.replace({ name: 'practice', query: { ...route.query, record: undefined } })
}
watch([() => Boolean(data.value), linkedMonth, () => route.query.record], openLinked, { immediate: true })

watch(() => linkedAction.value?.id, async (id) => {
  if (!id) return
  await nextTick()
  document.getElementById(`practice-action-${id}`)?.scrollIntoView({ block: 'nearest' })
}, { flush: 'post', immediate: true })
</script>

<template>
  <PageHeader :title="t('nav.practice')">
    <Button v-if="linkedMonth" variant="ghost" icon="arrowLeft" :to="monthGoalLink(linkedMonth, queryId('year'))">{{ t('practice.backToMonth') }}</Button>
  </PageHeader>
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <template v-if="data">
      <Panel v-if="!data.skills.length">
        <EmptyState icon="dumbbell" :title="t('practice.none')" :description="t('practice.noneHint')">
          <Button variant="primary" icon="plus" @click="openSkill()">{{ t('practice.newSkill') }}</Button>
        </EmptyState>
      </Panel>
      <MasterDetail v-else :open="Boolean(chosen)" :back="{ name: 'practice' }" :back-label="t('practice.skills')">
        <template #list>
          <Panel :title="t('practice.skills')">
            <template #actions><AddMenu :label="t('practice.newSkill')" :items="[{ label: t('practice.newSkill'), run: () => openSkill() }]" /></template>
            <RowList>
              <Row
                v-for="item in data.skills" :key="recordKey('skills', item.id)" :title="item.name" :to="{ name: 'practice', query: { skill: item.id } }" :current="item.id === skill?.id && !isCompact"
              >
                <template #meta>
                  <span>{{ t('practice.count', { n: practices(item.id).recorded.length }) }}</span>
                  <span v-if="practices(item.id).minutes">{{ formatMinutes(practices(item.id).minutes) }}</span>
                </template>
              </Row>
            </RowList>
          </Panel>
        </template>
        <template v-if="skill">
          <Panel :title="skill.name" :note="current.recorded.length ? t('practice.totalTime', { time: formatMinutes(current.minutes) }) : undefined">
            <template #actions>
              <RowActions
                visible :name="skill.name" :items="[
                  { label: t('practice.renameSkill'), icon: 'edit', run: () => openSkill(skill) },
                  { label: t('common.delete'), icon: 'trash', destructive: true, run: (anchor) => void removeSkill(skill!, anchor) },
                ]"
              />
            </template>
            <TaskProgress :label="t('practice.progress')" :completed="current.recorded.length" :total="current.total" />
            <Facts :items="[{ label: t('practice.lastFeedback'), value: last?.feedback }, { label: t('practice.nextStep'), value: last?.nextStep }]" />
            <div class="grid grid-cols-2 gap-2 md:flex">
              <Button variant="primary" icon="plus" @click="openEditor('record')">{{ t('practice.record') }}</Button>
              <Button icon="calendar" @click="openEditor('schedule', { monthGoalId: linkedMonth })">{{ t('practice.plan') }}</Button>
            </div>
          </Panel>
          <Panel
            v-for="group in [
              { key: 'planned', title: t('practice.planned'), actions: current.planned, empty: t('practice.nonePlanned') },
              { key: 'recorded', title: t('practice.recorded'), actions: current.recorded, empty: t('practice.noneRecorded') },
            ]" :key="group.key" :title="group.title" :note="group.actions.length ? String(group.actions.length) : undefined"
          >
            <RowList v-if="group.actions.length">
              <ActionRow
                v-for="action in group.actions" :id="`practice-action-${action.id}`" :key="recordKey('actions', action.id)" :records="records" :action="action" hide-source show-date :record="group.key === 'recorded'"
                :current="action.id === linkedAction?.id" @edit="openEditor('edit', { action })"
              >
                <Facts
                  :items="[
                    { label: t('practice.difficulty'), value: action.difficulty }, { label: t('practice.method'), value: action.method },
                    { label: t('practice.feedback'), value: action.result?.feedback }, { label: t('practice.nextStep'), value: action.result?.nextStep },
                  ]"
                />
                <TextLink v-if="action.monthGoalId" icon="target" :to="monthGoalLink(action.monthGoalId, action.annualYear, action.scheduled === false ? undefined : action.id)">{{ t('practice.openMonth') }}</TextLink>
              </ActionRow>
            </RowList>
            <EmptyState v-else size="sm" :title="group.empty" />
          </Panel>
        </template>
      </MasterDetail>

      <PracticeEditor
        v-if="editor.draft" v-model="editor.draft" :skills="data.skills" :error="editor.error" @submit="submitPractice" @close="editor.close()"
      />
      <FormDialog
        :open="Boolean(skillForm.draft)" :title="t(skillForm.draft?.id ? 'practice.renameSkill' : 'practice.newSkill')" :submit-label="t('practice.saveSkill')"
        :error="skillForm.error" @submit="submitSkill" @close="skillForm.close()"
      >
        <Field v-if="skillForm.draft" :label="t('practice.skillName')"><Input v-model="skillForm.draft.name" maxlength="200" required autofocus /></Field>
      </FormDialog>
    </template>
  </AsyncContent>
</template>
