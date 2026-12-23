import type { Action, PracticeResult } from '@/api'
import type { PlannedActionInput } from '@/planning'

export const practiceMinutesLimit = 1440

export interface PracticeResultDraft extends Omit<PracticeResult, 'minutes'> {
  minutes: number | ''
}

export function practiceResultDraft(date: string, result?: PracticeResult | null): PracticeResultDraft {
  return result ? { ...result } : { practicedOn: date, minutes: '', feedback: '', nextStep: '' }
}

/** The form has made sure of the minutes. */
export function practiceResultFrom(draft: PracticeResultDraft): PracticeResult {
  return { ...draft, minutes: Number(draft.minutes) }
}

export interface PracticeDraft {
  /** Plans a practice, records one that happened, or corrects either. */
  mode: 'schedule' | 'record' | 'edit'
  action?: Action
  title: string
  date: string
  skillId: number
  difficulty: string
  method: string
  monthGoalId: number | null
  /** The year whose month goals are offered. */
  year: number
  result: PracticeResultDraft
}

export function practiceDraft(
  mode: PracticeDraft['mode'], { today, skillId, year, action, monthGoalId }: { today: string; skillId: number; year?: number; action?: Action; monthGoalId?: number },
): PracticeDraft {
  return {
    mode, action, title: action?.title ?? '', date: action?.date ?? today, skillId: action?.skillId ?? skillId,
    difficulty: action?.difficulty ?? '', method: action?.method ?? '', monthGoalId: action ? action.monthGoalId ?? null : monthGoalId ?? null,
    year: action?.annualYear ?? year ?? Number(today.slice(0, 4)), result: practiceResultDraft(today),
  }
}

export function practiceFrom({ mode, title, date, skillId, difficulty, method, monthGoalId, result }: PracticeDraft): PlannedActionInput {
  const recorded = mode === 'record' ? practiceResultFrom(result) : undefined
  return { kind: 'practice', title: title.trim(), date: recorded?.practicedOn ?? date, skillId, difficulty, method, monthGoalId, result: recorded }
}
