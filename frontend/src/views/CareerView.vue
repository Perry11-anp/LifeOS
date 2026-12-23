<script setup lang="ts">
import { computed, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { followActions, projectStages, putFollowUp, readCareer, saveContact, saveProject } from '@/career'
import type { Contact, Project, ProjectStage } from '@/career'
import AddMenu from '@/components/AddMenu.vue'
import MasterDetail from '@/components/MasterDetail.vue'
import ContactDetail from '@/components/career/ContactDetail.vue'
import ProjectDetail from '@/components/career/ProjectDetail.vue'
import { AsyncContent } from '@/components/ui/async-content'
import { Button } from '@/components/ui/button'
import { DatePicker } from '@/components/ui/date-picker'
import { FormDialog } from '@/components/ui/dialog'
import { EmptyState } from '@/components/ui/empty-state'
import { Field } from '@/components/ui/field'
import { Input, Textarea } from '@/components/ui/input'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { Row, RowList } from '@/components/ui/row'
import { SegmentedControl } from '@/components/ui/segmented-control'
import { confirmDelete } from '@/composables/delete'
import { isCompact } from '@/composables/media'
import { drop, put, useForm, useRecords, watchRecords } from '@/composables/records'
import { focusInitialDashboardRecord } from '@/home-source'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import { newId, recordKey, sameRecord } from '@/new-records'
import { scheduleShortcuts } from '@/shortcuts'

const route = useRoute()
const router = useRouter()
const records = useRecords(readCareer)
const { loadError, load, apply } = records
const data = computed(() => records.data.value && followActions(records.data.value))

// What is being worked on comes first.
const stages = ['active', 'planned', 'completed'] as const satisfies readonly ProjectStage[]
const groups = computed(() => stages
  .map((stage) => ({ stage, projects: data.value?.projects.filter(({ status }) => status === stage) ?? [] }))
  .filter(({ projects }) => projects.length))
const chosenContact = computed(() => data.value?.contacts.find(({ id }) => sameRecord(id, route.query.contact)))
const chosenProject = computed(() => data.value?.projects.find(({ id }) => sameRecord(id, route.query.project)))
// Beside the lists there is always something to look at; alone on a narrow screen the lists come first.
const preset = computed(() => !isCompact.value && !chosenContact.value && !chosenProject.value)
const project = computed(() => chosenProject.value ?? (preset.value ? groups.value[0]?.projects[0] : undefined))
const contact = computed(() => chosenContact.value ?? (preset.value && !project.value ? data.value?.contacts[0] : undefined))

const detail = useTemplateRef<HTMLElement>('detail')
focusInitialDashboardRecord(() => (chosenContact.value ?? chosenProject.value) ? detail.value?.querySelector('h2') ?? null : null)

const stageOptions = computed(() => projectStages.map((value) => ({ value, label: t(`career.stage.${value}`) })))
const projectForm = useForm<{ project?: Project; name: string; status: ProjectStage; delivery: string; deadline: string; nextStep: string; actionDate: string }>()
const contactForm = useForm<{ contact?: Contact; name: string; background: string; frequency: number | ''; nextDate: string }>()

function openProject(item?: Project) {
  projectForm.open({
    project: item, name: item?.name ?? '', status: item?.status ?? 'planned', delivery: item?.delivery ?? '',
    deadline: item?.deadline ?? '', nextStep: item?.nextStep ?? '', actionDate: item?.actionDate ?? '',
  })
}

function openContact(item?: Contact) {
  contactForm.open({ contact: item, name: item?.name ?? '', background: item?.background ?? '', frequency: item?.frequency ?? '', nextDate: item?.nextDate ?? '' })
}

function submitProject() {
  const { project: item, name, status, delivery, deadline, nextStep, actionDate } = projectForm.draft!
  const id = item?.id ?? newId()
  const values = {
    name: name.trim(), status, delivery, deadline: deadline || null,
    // A step that is in the daily plan already is changed in the list of steps.
    ...(!item?.actionId && { nextStep: nextStep.trim(), actionDate: actionDate || null }),
  }
  const stepId = values.actionDate ? newId() : undefined
  void projectForm.send(() => apply(() => saveProject(values, id, stepId), ({ projects, actions }) => {
    put(projects, { id, ...values })
    if (stepId) put(actions, { id: stepId, title: nextStep.trim(), date: actionDate, completed: false, kind: 'project', projectId: id })
  }))
  void router.replace({ name: 'career', query: { project: id } })
}

function submitContact() {
  const { contact: item, name, background, frequency, nextDate } = contactForm.draft!
  const id = item?.id ?? newId()
  const values = { name: name.trim(), background, frequency: Number(frequency) || null, nextDate: nextDate || null }
  const followUpId = nextDate && !item?.actionId ? newId() : undefined
  void contactForm.send(() => apply(() => saveContact(values, id, followUpId), ({ contacts, actions }) => {
    put(contacts, { id, ...values })
    putFollowUp(actions, { id, name: values.name }, values.nextDate, followUpId)
  }))
  void router.replace({ name: 'career', query: { contact: id } })
}

async function removeProject(item: Project, anchor: HTMLElement) {
  const todos = data.value!.todos.filter(({ projectId }) => projectId === item.id).length
  if (!await confirmDelete({
    name: item.name, description: t('career.deleteProjectNote'), anchor, record: { resource: 'career-projects', id: item.id },
    details: todos ? [t('career.todoCount', { n: todos })] : undefined,
  })) return
  await router.replace({ name: 'career' })
  await load(({ projects }) => drop(projects, item.id))
}

async function removeContact(item: Contact, anchor: HTMLElement) {
  const talks = data.value!.communications.filter(({ contactId }) => contactId === item.id).length
  if (!await confirmDelete({
    name: item.name, description: t('career.deleteContactNote'), anchor, record: { resource: 'career-contacts', id: item.id },
    details: talks ? [t('career.talkCount', { n: talks })] : undefined,
  })) return
  await router.replace({ name: 'career' })
  await load(({ contacts }) => drop(contacts, item.id))
}

// Another record under an open form closes it; a link that comes to create something opens it.
watchRecords(['project', 'contact', 'new'], () => {
  projectForm.close()
  contactForm.close()
})
watch(() => route.query.new, (creating) => {
  if (creating === 'project') openProject()
  if (creating === 'contact') openContact()
}, { immediate: true })
</script>

<template>
  <PageHeader :title="t('nav.career')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load()">
    <template v-if="data">
      <MasterDetail :open="Boolean(chosenProject || chosenContact)" :back="{ name: 'career' }" :back-label="t('career.list')">
        <template #list>
          <Panel :title="t('career.projects')">
            <template #actions><AddMenu :label="t('career.newProject')" :items="[{ label: t('career.newProject'), run: () => openProject() }]" /></template>
            <EmptyState v-if="!data.projects.length" size="sm" :title="t('career.noProjects')"><Button size="sm" icon="plus" @click="openProject()">{{ t('career.newProject') }}</Button></EmptyState>
            <section v-for="group in groups" :key="group.stage" :aria-label="t(`career.stage.${group.stage}`)">
              <h3 class="mb-1 text-caption text-muted-foreground">{{ t(`career.stage.${group.stage}`) }}</h3>
              <RowList>
                <Row
                  v-for="item in group.projects" :key="recordKey('career-projects', item.id)" :title="item.name" :to="{ name: 'career', query: { project: item.id } }" :current="item.id === project?.id && !isCompact"
                >
                  <template v-if="item.deadline || (item.nextStep && !item.actionCompleted)" #meta>
                    <span v-if="item.nextStep && !item.actionCompleted">{{ item.nextStep }}</span>
                    <time v-if="item.deadline" :datetime="item.deadline">{{ t('career.due', { date: formatDate(item.deadline) }) }}</time>
                  </template>
                </Row>
              </RowList>
            </section>
          </Panel>
          <Panel :title="t('career.contacts')">
            <template #actions><AddMenu :label="t('career.newContact')" :items="[{ label: t('career.newContact'), run: () => openContact() }]" /></template>
            <RowList v-if="data.contacts.length">
              <Row v-for="item in data.contacts" :key="recordKey('career-contacts', item.id)" :title="item.name" :to="{ name: 'career', query: { contact: item.id } }" :current="item.id === contact?.id && !isCompact">
                <template v-if="item.nextDate" #meta>
                  <time :datetime="item.nextDate" :class="{ 'text-destructive': item.nextDate < data.today }">{{ t(item.nextDate < data.today ? 'career.overdue' : 'career.nextOn', { date: formatDate(item.nextDate) }) }}</time>
                </template>
              </Row>
            </RowList>
            <EmptyState v-else size="sm" :title="t('career.noContacts')"><Button size="sm" icon="plus" @click="openContact()">{{ t('career.newContact') }}</Button></EmptyState>
          </Panel>
        </template>
        <div ref="detail" class="contents">
          <ContactDetail v-if="contact" :key="recordKey('career-contacts', contact.id)" :contact="contact" :data="data" :records="records" @edit="openContact(contact)" @remove="removeContact(contact, $event)" />
          <ProjectDetail v-else-if="project" :key="recordKey('career-projects', project.id)" :project="project" :data="data" :records="records" @edit="openProject(project)" @remove="removeProject(project, $event)" />
          <Panel v-else><EmptyState icon="briefcase" :title="t('career.none')" :description="t('career.noneHint')" /></Panel>
        </div>
      </MasterDetail>
    </template>
    <FormDialog
      :open="Boolean(projectForm.draft)" :title="t(projectForm.draft?.project ? 'career.editProject' : 'career.newProject')" :submit-label="t('career.saveProject')" :error="projectForm.error"
      @submit="submitProject" @close="projectForm.close()"
    >
      <template v-if="projectForm.draft">
        <Field :label="t('career.projectName')"><Input v-model="projectForm.draft.name" maxlength="200" required autofocus /></Field>
        <Field :label="t('career.stageLabel')" group><SegmentedControl v-model="projectForm.draft.status" :label="t('career.stageLabel')" :options="stageOptions" /></Field>
        <Field :label="t('career.delivery')" optional><Textarea v-model="projectForm.draft.delivery" rows="2" maxlength="2000" /></Field>
        <Field :label="t('career.deadline')" optional><DatePicker v-model="projectForm.draft.deadline" /></Field>
        <div v-if="!projectForm.draft.project?.actionId" class="grid gap-3 md:grid-cols-2">
          <Field :label="t('career.nextStep')" :optional="!projectForm.draft.actionDate"><Input v-model="projectForm.draft.nextStep" maxlength="200" :required="Boolean(projectForm.draft.actionDate)" /></Field>
          <Field :label="t('career.stepDate')" optional><DatePicker v-model="projectForm.draft.actionDate" :shortcuts="scheduleShortcuts()" /></Field>
        </div>
      </template>
    </FormDialog>
    <FormDialog
      :open="Boolean(contactForm.draft)" :title="t(contactForm.draft?.contact ? 'career.editContact' : 'career.newContact')" :submit-label="t('career.saveContact')" :error="contactForm.error"
      @submit="submitContact" @close="contactForm.close()"
    >
      <template v-if="contactForm.draft">
        <Field :label="t('career.contactName')"><Input v-model="contactForm.draft.name" maxlength="190" required autofocus /></Field>
        <Field :label="t('career.background')" optional><Textarea v-model="contactForm.draft.background" rows="2" maxlength="2000" /></Field>
        <div class="grid gap-3 md:grid-cols-2">
          <Field :label="t('career.frequencyDays')" optional><Input v-model="contactForm.draft.frequency" type="number" min="1" max="3650" step="1" inputmode="numeric" /></Field>
          <Field :label="t('career.nextFollowUp')" optional><DatePicker v-model="contactForm.draft.nextDate" :shortcuts="scheduleShortcuts()" /></Field>
        </div>
      </template>
    </FormDialog>
  </AsyncContent>
</template>
