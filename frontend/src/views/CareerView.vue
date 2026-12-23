<script setup lang="ts">
import { computed, ref, useTemplateRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { projectStages, readCareer, saveContact, saveProject } from '@/career'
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
import { useRecords } from '@/composables/records'
import { focusInitialDashboardRecord } from '@/home-source'
import { t } from '@/i18n'
import { formatDate } from '@/i18n/format'
import { scheduleShortcuts } from '@/shortcuts'

const route = useRoute()
const router = useRouter()
const { data, loadError, formError, saving, load, save } = useRecords(readCareer)

// What is being worked on comes first.
const stages = ['active', 'planned', 'completed'] as const satisfies readonly ProjectStage[]
const groups = computed(() => stages
  .map((stage) => ({ stage, projects: data.value?.projects.filter(({ status }) => status === stage) ?? [] }))
  .filter(({ projects }) => projects.length))
const chosenContact = computed(() => data.value?.contacts.find(({ id }) => String(id) === route.query.contact))
const chosenProject = computed(() => data.value?.projects.find(({ id }) => String(id) === route.query.project))
// Beside the lists there is always something to look at; alone on a narrow screen the lists come first.
const preset = computed(() => !isCompact.value && !chosenContact.value && !chosenProject.value)
const project = computed(() => chosenProject.value ?? (preset.value ? groups.value[0]?.projects[0] : undefined))
const contact = computed(() => chosenContact.value ?? (preset.value && !project.value ? data.value?.contacts[0] : undefined))

const detail = useTemplateRef<HTMLElement>('detail')
focusInitialDashboardRecord(() => (chosenContact.value ?? chosenProject.value) ? detail.value?.querySelector('h2') ?? null : null)

const stageOptions = computed(() => projectStages.map((value) => ({ value, label: t(`career.stage.${value}`) })))
const projectForm = ref<{ project?: Project; name: string; status: ProjectStage; delivery: string; deadline: string; nextStep: string; actionDate: string }>()
const contactForm = ref<{ id?: number; name: string; background: string; frequency: number | ''; nextDate: string }>()

function openProject(item?: Project) {
  projectForm.value = {
    project: item, name: item?.name ?? '', status: item?.status ?? 'planned', delivery: item?.delivery ?? '',
    deadline: item?.deadline ?? '', nextStep: item?.nextStep ?? '', actionDate: item?.actionDate ?? '',
  }
  formError.value = ''
}

function openContact(item?: Contact) {
  contactForm.value = { id: item?.id, name: item?.name ?? '', background: item?.background ?? '', frequency: item?.frequency ?? '', nextDate: item?.nextDate ?? '' }
  formError.value = ''
}

function submitProject() {
  const { project: item, nextStep, actionDate, deadline, ...values } = projectForm.value!
  void save(async () => {
    const saved = await saveProject({
      ...values, deadline: deadline || null,
      // A step that is in the daily plan already is changed in the list of steps.
      ...(!item?.actionId && { nextStep, actionDate: actionDate || null }),
    }, item?.id)
    projectForm.value = undefined
    await router.replace({ name: 'career', query: { project: saved.id } })
  })
}

function submitContact() {
  const { id, frequency, nextDate, ...values } = contactForm.value!
  void save(async () => {
    const saved = await saveContact({ ...values, frequency: Number(frequency) || null, nextDate: nextDate || null }, id)
    contactForm.value = undefined
    await router.replace({ name: 'career', query: { contact: saved.id } })
  })
}

async function removeProject(item: Project, anchor: HTMLElement) {
  const todos = data.value!.todos.filter(({ projectId }) => projectId === item.id).length
  if (!await confirmDelete({
    name: item.name, description: t('career.deleteProjectNote'), anchor, record: { resource: 'career-projects', id: item.id },
    details: todos ? [t('career.todoCount', { n: todos })] : undefined,
  })) return
  await router.replace({ name: 'career' })
  await load()
}

async function removeContact(item: Contact, anchor: HTMLElement) {
  const talks = data.value!.communications.filter(({ contactId }) => contactId === item.id).length
  if (!await confirmDelete({
    name: item.name, description: t('career.deleteContactNote'), anchor, record: { resource: 'career-contacts', id: item.id },
    details: talks ? [t('career.talkCount', { n: talks })] : undefined,
  })) return
  await router.replace({ name: 'career' })
  await load()
}

// Another record under an open form closes it; a link that comes to create something opens it.
watch(() => route.query, (query) => {
  projectForm.value = undefined
  contactForm.value = undefined
  if (query.new === 'project') openProject()
  if (query.new === 'contact') openContact()
}, { immediate: true })
</script>

<template>
  <PageHeader :title="t('nav.career')" />
  <AsyncContent :ready="Boolean(data)" :error="loadError" @retry="load">
    <template v-if="data">
      <MasterDetail :open="Boolean(chosenProject || chosenContact)" :back="{ name: 'career' }" :back-label="t('career.list')">
        <template #list>
          <Panel :title="t('career.projects')">
            <template #actions><AddMenu :label="t('career.newProject')" :items="[{ label: t('career.newProject'), run: () => openProject() }]" /></template>
            <EmptyState v-if="!data.projects.length" size="sm" :title="t('career.noProjects')"><Button size="sm" icon="plus" @click="openProject()">{{ t('career.newProject') }}</Button></EmptyState>
            <section v-for="group in groups" :key="group.stage" :aria-label="t(`career.stage.${group.stage}`)">
              <h3 class="mb-0.5 text-caption text-muted-foreground">{{ t(`career.stage.${group.stage}`) }}</h3>
              <RowList>
                <Row
                  v-for="item in group.projects" :key="item.id" :title="item.name" :to="{ name: 'career', query: { project: item.id } }" :current="item.id === project?.id && !isCompact"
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
              <Row v-for="item in data.contacts" :key="item.id" :title="item.name" :to="{ name: 'career', query: { contact: item.id } }" :current="item.id === contact?.id && !isCompact">
                <template v-if="item.nextDate" #meta>
                  <time :datetime="item.nextDate" :class="{ 'text-destructive': item.nextDate < data.today }">{{ t(item.nextDate < data.today ? 'career.overdue' : 'career.nextOn', { date: formatDate(item.nextDate) }) }}</time>
                </template>
              </Row>
            </RowList>
            <EmptyState v-else size="sm" :title="t('career.noContacts')"><Button size="sm" icon="plus" @click="openContact()">{{ t('career.newContact') }}</Button></EmptyState>
          </Panel>
        </template>
        <div ref="detail" class="contents">
          <ContactDetail v-if="contact" :key="contact.id" :contact="contact" :data="data" :refresh="load" @edit="openContact(contact)" @remove="removeContact(contact, $event)" />
          <ProjectDetail v-else-if="project" :key="project.id" :project="project" :data="data" :refresh="load" @edit="openProject(project)" @remove="removeProject(project, $event)" />
          <Panel v-else><EmptyState icon="briefcase" :title="t('career.none')" :description="t('career.noneHint')" /></Panel>
        </div>
      </MasterDetail>
    </template>
    <FormDialog
      :open="Boolean(projectForm)" :title="t(projectForm?.project ? 'career.editProject' : 'career.newProject')" :submit-label="t('career.saveProject')" :busy="saving" :error="formError"
      @submit="submitProject" @close="projectForm = undefined"
    >
      <template v-if="projectForm">
        <Field :label="t('career.projectName')"><Input v-model="projectForm.name" maxlength="200" required autofocus /></Field>
        <Field :label="t('career.stageLabel')" group><SegmentedControl v-model="projectForm.status" :label="t('career.stageLabel')" :options="stageOptions" /></Field>
        <Field :label="t('career.delivery')" optional><Textarea v-model="projectForm.delivery" rows="2" maxlength="2000" /></Field>
        <Field :label="t('career.deadline')" optional><DatePicker v-model="projectForm.deadline" /></Field>
        <div v-if="!projectForm.project?.actionId" class="grid gap-3 md:grid-cols-2">
          <Field :label="t('career.nextStep')" :optional="!projectForm.actionDate"><Input v-model="projectForm.nextStep" maxlength="200" :required="Boolean(projectForm.actionDate)" /></Field>
          <Field :label="t('career.stepDate')" optional><DatePicker v-model="projectForm.actionDate" :shortcuts="scheduleShortcuts()" /></Field>
        </div>
      </template>
    </FormDialog>
    <FormDialog
      :open="Boolean(contactForm)" :title="t(contactForm?.id ? 'career.editContact' : 'career.newContact')" :submit-label="t('career.saveContact')" :busy="saving" :error="formError"
      @submit="submitContact" @close="contactForm = undefined"
    >
      <template v-if="contactForm">
        <Field :label="t('career.contactName')"><Input v-model="contactForm.name" maxlength="190" required autofocus /></Field>
        <Field :label="t('career.background')" optional><Textarea v-model="contactForm.background" rows="2" maxlength="2000" /></Field>
        <div class="grid gap-3 md:grid-cols-2">
          <Field :label="t('career.frequencyDays')" optional><Input v-model="contactForm.frequency" type="number" min="1" max="3650" step="1" inputmode="numeric" /></Field>
          <Field :label="t('career.nextFollowUp')" optional><DatePicker v-model="contactForm.nextDate" :shortcuts="scheduleShortcuts()" /></Field>
        </div>
      </template>
    </FormDialog>
  </AsyncContent>
</template>
