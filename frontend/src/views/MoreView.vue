<script setup lang="ts">
import { Icon } from '@/components/ui/icon'
import { PageHeader } from '@/components/ui/page-header'
import { Panel } from '@/components/ui/panel'
import { Row, RowList } from '@/components/ui/row'
import { t } from '@/i18n'
import { moreNavigation } from '@/navigation'
</script>

<template>
  <PageHeader :title="t('nav.more')" />
  <Panel as="nav" :aria-label="t('shell.morePages')">
    <RowList>
      <Row v-for="page in moreNavigation" :key="page.name" :title="t(`nav.${page.name}`)" :to="{ name: page.name }">
        <template #leading><Icon :name="page.icon" :size="20" class="text-primary-ink" /></template>
        <template #trailing><Icon name="chevronRight" class="text-faint-foreground" /></template>
      </Row>
    </RowList>
  </Panel>
</template>
