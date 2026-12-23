import { request } from '@/api'
import { confirm } from '@/components/ui/confirm'
import { t } from '@/i18n'

interface Deletion {
  name: string
  /** What happens to the records around it. */
  description?: string
  /** Records that go with it. Naming any asks in a dialog instead of a small popover. */
  details?: string[]
  /** The button that was pressed. */
  anchor: HTMLElement
  /** Where the record lives, or how to remove it when that is not a plain DELETE. */
  record?: { resource: string; id: number }
  remove?: () => Promise<unknown>
}

/** Asks, deletes, and resolves to whether the record is gone. A failure is shown where the question stands. */
export function confirmDelete({ name, description, details, anchor, record, remove }: Deletion) {
  const large = Boolean(details?.length)
  return confirm({
    title: t('delete.title', { name }),
    description: [description, t('delete.permanent')].filter(Boolean).join(t('common.sentenceGap')),
    details,
    confirmLabel: t('common.delete'),
    destructive: true,
    anchor: large ? undefined : anchor,
    action: remove ?? (() => request(`/api/${record!.resource}/${record!.id}`, 'failed.delete', { method: 'DELETE' }, true)),
  })
}
