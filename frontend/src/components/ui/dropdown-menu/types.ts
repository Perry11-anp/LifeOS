import type { RouteLocationRaw } from 'vue-router'
import type { IconName } from '../icon'

export interface MenuItem {
  label: string
  icon?: IconName
  /** Opens a page; everything else calls `run`. */
  to?: RouteLocationRaw
  run?: () => void
  disabled?: boolean
  destructive?: boolean
}
