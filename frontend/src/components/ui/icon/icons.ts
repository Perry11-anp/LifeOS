// The app's icon set: Kubai Icons, line style, with the filled drawing for a chosen item.
// Names say what an icon means here, so a drawing can be swapped in one place.
import ArrowLeft from 'kubai-icons-vue/line/icons/arrow-left'
import BookOpen from 'kubai-icons-vue/line/icons/book-open'
import Briefcase from 'kubai-icons-vue/line/icons/briefcase'
import CalendarClock from 'kubai-icons-vue/line/icons/calendar-clock'
import CalendarDays from 'kubai-icons-vue/line/icons/calendar-days'
import Check from 'kubai-icons-vue/line/icons/check'
import ChevronDown from 'kubai-icons-vue/line/icons/chevron-down'
import ChevronLeft from 'kubai-icons-vue/line/icons/chevron-left'
import ChevronRight from 'kubai-icons-vue/line/icons/chevron-right'
import CircleAlert from 'kubai-icons-vue/line/icons/circle-alert'
import CircleCheck from 'kubai-icons-vue/line/icons/circle-check'
import ClipboardCheck from 'kubai-icons-vue/line/icons/clipboard-check'
import Copy from 'kubai-icons-vue/line/icons/copy'
import Download from 'kubai-icons-vue/line/icons/download'
import Dumbbell from 'kubai-icons-vue/line/icons/dumbbell'
import Flag from 'kubai-icons-vue/line/icons/flag'
import FolderInput from 'kubai-icons-vue/line/icons/folder-input'
import HeartPulse from 'kubai-icons-vue/line/icons/heart-pulse'
import Home from 'kubai-icons-vue/line/icons/home'
import Image from 'kubai-icons-vue/line/icons/image'
import Link from 'kubai-icons-vue/line/icons/link'
import ListTodo from 'kubai-icons-vue/line/icons/list-todo'
import LoaderCircle from 'kubai-icons-vue/line/icons/loader-circle'
import LogOut from 'kubai-icons-vue/line/icons/log-out'
import MoreHorizontal from 'kubai-icons-vue/line/icons/more-horizontal'
import NotebookPen from 'kubai-icons-vue/line/icons/notebook-pen'
import Palette from 'kubai-icons-vue/line/icons/palette'
import Pencil from 'kubai-icons-vue/line/icons/pencil'
import Plus from 'kubai-icons-vue/line/icons/plus'
import Repeat from 'kubai-icons-vue/line/icons/repeat'
import Search from 'kubai-icons-vue/line/icons/search'
import Settings from 'kubai-icons-vue/line/icons/settings'
import Sidebar from 'kubai-icons-vue/line/icons/sidebar'
import Sparkles from 'kubai-icons-vue/line/icons/sparkles'
import Star from 'kubai-icons-vue/line/icons/star'
import Target from 'kubai-icons-vue/line/icons/target'
import Trash from 'kubai-icons-vue/line/icons/trash'
import Undo from 'kubai-icons-vue/line/icons/undo'
import Unlink from 'kubai-icons-vue/line/icons/unlink'
import Upload from 'kubai-icons-vue/line/icons/upload'
import Users from 'kubai-icons-vue/line/icons/users'
import Wallet from 'kubai-icons-vue/line/icons/wallet'
import X from 'kubai-icons-vue/line/icons/x'

export const icons = {
  alert: CircleAlert,
  arrowLeft: ArrowLeft,
  book: BookOpen,
  briefcase: Briefcase,
  calendar: CalendarDays,
  check: Check,
  chevronDown: ChevronDown,
  chevronLeft: ChevronLeft,
  chevronRight: ChevronRight,
  copy: Copy,
  done: CircleCheck,
  download: Download,
  dumbbell: Dumbbell,
  edit: Pencil,
  flag: Flag,
  health: HeartPulse,
  home: Home,
  image: Image,
  journal: NotebookPen,
  link: Link,
  loader: LoaderCircle,
  logOut: LogOut,
  more: MoreHorizontal,
  moveIn: FolderInput,
  palette: Palette,
  plus: Plus,
  repeat: Repeat,
  reschedule: CalendarClock,
  result: ClipboardCheck,
  search: Search,
  settings: Settings,
  sidebar: Sidebar,
  sparkles: Sparkles,
  star: Star,
  target: Target,
  todo: ListTodo,
  trash: Trash,
  undo: Undo,
  unlink: Unlink,
  upload: Upload,
  users: Users,
  wallet: Wallet,
  x: X,
} as const

export type IconName = keyof typeof icons
