import { lazyComponent } from '@/lazy'

/** With its date arithmetic it is a good part of the app's code, and no page shows one before it is asked for. */
export const Calendar = lazyComponent(() => import('./Calendar.vue'))
