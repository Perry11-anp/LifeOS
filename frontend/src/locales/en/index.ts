import type { Messages } from '../zh-CN'
import career from './career'
import common from './common'
import health from './health'
import home from './home'
import library from './library'
import planning from './planning'
import settings from './settings'
import shell from './shell'
import wealth from './wealth'

const messages: Messages = { ...common, ...shell, ...home, ...planning, ...career, ...health, ...wealth, ...library, ...settings }

export default messages
export { translateServer } from './server'
