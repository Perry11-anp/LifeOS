<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { t } from '@/i18n'
import { moreNavigation, morePage, pageIcon, tabNames } from '@/navigation'
import { quickCreateActions, useQuickCreateLinks } from '@/quick-create'
import { Dialog } from '@/components/ui/dialog'
import { Icon } from '@/components/ui/icon'

const route = useRoute()
const createLink = useQuickCreateLinks()
const creating = ref(false)
const tabs = [
  ...tabNames.map((name) => ({ name, icon: pageIcon[name] })),
  { name: morePage.name, icon: morePage.icon },
]
// Pages that live under 更多 light up its tab.
const active = computed(() => moreNavigation.some(({ name }) => name === route.name) ? morePage.name : route.name)
const current = computed(() => tabs.find(({ name }) => name === active.value))
// + takes the middle of the five places.
const place = (index: number) => index < 2 ? index : index + 1

// The bar makes way while the page moves down and comes back on the way up. A jump of more than a screen, such as a
// restored position, does not count.
const folded = ref(false)
let last = 0
let turned = 0
function follow() {
  const top = Math.max(0, Math.min(window.scrollY, document.documentElement.scrollHeight - window.innerHeight))
  const step = top - last
  last = top
  if (top <= 48) folded.value = false
  if (top <= 48 || Math.abs(step) > window.innerHeight || Math.sign(step) !== Math.sign(turned)) turned = 0
  if (top <= 48 || Math.abs(step) > window.innerHeight) return
  turned += step
  if (Math.abs(turned) >= 8) folded.value = turned > 0
}
onMounted(() => window.addEventListener('scroll', follow, { passive: true }))
onBeforeUnmount(() => window.removeEventListener('scroll', follow))

watch(() => route.fullPath, () => {
  creating.value = false
  folded.value = false
})

// Tapping the tab of the page being looked at goes back to its top.
function toTop(name: string) {
  if (route.name === name) window.scrollTo({ top: 0, behavior: 'smooth' })
}
</script>

<template>
  <nav
    :aria-label="t('shell.tabBar')" class="fixed inset-x-2 bottom-[calc(12px+var(--safe-bottom))] z-30 mx-auto h-(--tab-bar-height) max-w-sm" @focusin="folded = false"
  >
    <span
      aria-hidden="true" class="frost-bar absolute rounded-full shadow-popover transition-[inset] duration-(--duration-slow) ease-glide"
      :class="folded ? 'inset-x-[calc(50%-60px)] inset-y-1' : 'inset-0'"
    ></span>
    <div class="relative grid h-full grid-cols-5 p-1 transition-[opacity,scale] duration-(--duration)" :class="{ 'pointer-events-none scale-95 opacity-0': folded }">
      <span
        v-if="current" aria-hidden="true" class="absolute inset-y-1 left-1 w-[calc((100%-2*var(--unit))/5)] rounded-full bg-accent-selected transition-[translate] duration-(--duration-pop) ease-glide"
        :style="{ translate: `${place(tabs.indexOf(current)) * 100}% 0` }"
      ></span>
      <template v-for="(tab, index) in tabs" :key="tab.name">
        <button
          v-if="index === 2" type="button" aria-haspopup="dialog" :aria-label="t('quickCreate.title')"
          class="glass-primary focus-ring grid size-8 place-items-center justify-self-center rounded-full text-primary-foreground transition-[scale] duration-(--duration-fast) active:scale-92" @click="creating = true"
        ><Icon name="plus" :size="24" /></button>
        <RouterLink v-slot="{ href, navigate }" :to="{ name: tab.name }" custom>
          <a
            :href="href" :aria-current="tab.name === route.name ? 'page' : tab.name === active ? 'location' : undefined"
            class="focus-ring relative grid place-content-center justify-items-center rounded-full text-[11px] leading-3 font-medium text-muted-foreground transition-[scale,color] active:scale-94 aria-[current]:text-primary-ink"
            @click="toTop(tab.name); navigate($event)"
          ><Icon :name="tab.icon" :size="24" :filled="tab.name === active" />{{ t(`tab.${tab.name}`) }}</a>
        </RouterLink>
      </template>
    </div>
    <button
      v-if="current" type="button" tabindex="-1" :aria-label="t('shell.expandTabBar')" :aria-hidden="!folded"
      class="absolute inset-0 flex items-center justify-center gap-1 text-body font-medium text-primary-ink transition-opacity duration-(--duration)"
      :class="{ 'pointer-events-none opacity-0': !folded }" @click="folded = false"
    ><Icon :name="current.icon" filled />{{ t(`tab.${current.name}`) }}</button>
  </nav>
  <Dialog :open="creating" :title="t('quickCreate.title')" @close="creating = false">
    <nav :aria-label="t('quickCreate.title')" class="-mx-1 grid">
      <RouterLink
        v-for="action in quickCreateActions" :key="action.name" :to="createLink(action.name)" :replace="route.name === action.name"
        class="flex min-h-9 items-center gap-2 rounded-control px-1 text-lead transition-colors active:bg-accent-pressed"
      >
        <span class="grid size-6 place-items-center rounded-full bg-primary-soft text-primary-ink"><Icon :name="action.icon" /></span>
        <span class="flex-1">{{ t(action.label) }}</span>
        <Icon name="chevronRight" class="text-faint-foreground" />
      </RouterLink>
    </nav>
  </Dialog>
</template>
