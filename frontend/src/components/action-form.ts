import { currentActionLink, relinked, saveActionLink, updateAction } from '@/api'
import type { Action, ActionLink, ActionSourceKind } from '@/api'
import { savePlannedAction } from '@/planning'

export interface ActionDraft {
  title: string
  date: string
  /** `temporary`, a kind and an id as `project:3`, or empty when its month goal is gone. */
  source: string
  /** For a practice, which keeps its skill and may count for a month goal. */
  skillId: number
  monthGoalId: number | null
}

export function actionDraft(action: Action): ActionDraft {
  const link = currentActionLink(action)
  return {
    title: action.title, date: action.date, source: !link ? '' : link.kind === 'temporary' ? 'temporary' : `${link.kind}:${link.sourceId}`,
    skillId: action.skillId ?? 0, monthGoalId: action.monthGoalId ?? null,
  }
}

/** The action as the form leaves it, and how to save that. Only what changed is sent, so sending it again after a failure does the rest. */
export function editedAction(action: Action, draft: ActionDraft): { after: Action; save: () => Promise<unknown> } {
  const { id } = action
  const before = actionDraft(action)
  const title = draft.title.trim()
  const { date, skillId, monthGoalId } = draft
  const named = { ...(title !== before.title && { title }), ...(date !== before.date && { date }) }
  const practice = action.kind === 'practice' && (skillId !== before.skillId || monthGoalId !== before.monthGoalId) ? { skillId, monthGoalId } : undefined
  const [kind, sourceId] = draft.source.split(':')
  const link: ActionLink | undefined = draft.source === before.source ? undefined
    : kind === 'temporary' ? { kind } : { kind: kind as ActionSourceKind, sourceId: Number(sourceId) }
  return {
    after: { ...(link ? relinked(action, link) : action), ...named, ...practice },
    save: () => Promise.all([
      Object.keys(named).length && updateAction(id, named),
      practice && savePlannedAction(practice, id),
      link && saveActionLink(id, link, currentActionLink(action)),
    ]),
  }
}
