import type { RouteLocationRaw } from 'vue-router'
import type { IconName } from '../icon'

export interface MenuItem {
  label: string
  icon?: IconName
  /** Opens a page; everything else calls `run`, with the button it was chosen from, for a popover to open next to. */
  to?: RouteLocationRaw
  run?: (button: HTMLElement) => void
  disabled?: boolean
  destructive?: boolean
}
