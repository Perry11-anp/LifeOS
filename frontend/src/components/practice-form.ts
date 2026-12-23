import type { PracticeResult } from '@/api'
import { t } from '@/i18n'

export const practiceMinutesLimit = 1440

export interface PracticeResultDraft extends Omit<PracticeResult, 'minutes'> {
  minutes: number | ''
}

export function practiceResultDraft(date: string, result?: PracticeResult | null): PracticeResultDraft {
  return result ? { ...result } : { practicedOn: date, minutes: '', feedback: '', nextStep: '' }
}

export function practiceResultFrom(draft: PracticeResultDraft): PracticeResult {
  const { minutes } = draft
  if (minutes === '' || !Number.isInteger(minutes) || minutes < 1 || minutes > practiceMinutesLimit) {
    throw new Error(t('field.range', { min: 1, max: practiceMinutesLimit }))
  }
  return { ...draft, minutes }
}
