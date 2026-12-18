import { ref } from 'vue'
import type { PlanningData } from '../../planning'

export type GoalChoice = PlanningData['annualChoices'][number]

// Every annual goal with the dream it serves, so a dream's progress follows its goals.
export const goals = ref<GoalChoice[]>([])

export function goalsOf(dreamId: number) {
  return goals.value.filter((goal) => goal.dreamId === dreamId)
}
