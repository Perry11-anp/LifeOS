import type { AnnualGoal, MonthGoal } from '@/planning'

export interface AnnualGoalDraft extends Omit<AnnualGoal, 'id' | 'year' | 'unit' | 'target' | 'achieved'> {
  /** The goal being edited; without one it is a new goal. */
  goal?: AnnualGoal
  /** Done when it is ticked, or when a number is reached. */
  measure: 'completion' | 'number'
  unit: string
  target: number | ''
  achieved: number | ''
}

export function annualGoalDraft(goal?: AnnualGoal, dreamId: number | null = null): AnnualGoalDraft {
  return {
    goal, measure: goal?.target != null ? 'number' : 'completion', title: goal?.title ?? '', dreamId: goal ? goal.dreamId : dreamId,
    criteria: goal?.criteria ?? '', priority: goal?.priority ?? '', progress: goal?.progress ?? '', completed: goal?.completed ?? false,
    unit: goal?.unit ?? '', target: goal?.target ?? '', achieved: goal?.achieved ?? '',
  }
}

export function annualGoalFrom({ measure, title, dreamId, criteria, priority, progress, completed, ...numbers }: AnnualGoalDraft, year: number): Omit<AnnualGoal, 'id'> {
  const values = { year, title: title.trim(), dreamId, criteria, priority, progress }
  if (measure === 'completion') return { ...values, unit: null, target: null, achieved: null, completed }
  const target = Number(numbers.target)
  const achieved = Number(numbers.achieved)
  return { ...values, unit: numbers.unit.trim(), target, achieved, completed: achieved >= target }
}

export interface MonthGoalDraft extends Omit<MonthGoal, 'id'> {
  /** The goal being edited; without one it is a new goal. */
  monthGoal?: MonthGoal
}

export function monthOfYear(year: number, month: number) {
  return `${String(year).padStart(4, '0')}-${String(month).padStart(2, '0')}`
}
