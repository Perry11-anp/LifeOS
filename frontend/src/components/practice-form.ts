import type { PracticeResult } from '../api'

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
    throw new Error(`实际时长须为 1 至 ${practiceMinutesLimit} 分钟。`)
  }
  return { ...draft, minutes }
}
