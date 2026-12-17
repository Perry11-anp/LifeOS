import ArrowLeft from 'reicon/icons/ArrowLeft'
import ArrowUpRight from 'reicon/icons/ArrowUpRight'
import BookOpen from 'reicon/icons/BookOpen'
import Briefcase from 'reicon/icons/Briefcase'
import Calendar from 'reicon/icons/Calendar'
import CalendarEdit from 'reicon/icons/CalendarEdit'
import ChartTrend from 'reicon/icons/ChartTrend'
import Check from 'reicon/icons/Check'
import ChevronDown from 'reicon/icons/ChevronDown'
import ChevronRight from 'reicon/icons/ChevronRight'
import ClipboardText from 'reicon/icons/ClipboardText'
import Clock from 'reicon/icons/Clock'
import Download from 'reicon/icons/Download'
import Dumbbells from 'reicon/icons/Dumbbells'
import Edit2 from 'reicon/icons/Edit2'
import Flag from 'reicon/icons/Flag'
import HeartPulse from 'reicon/icons/HeartPulse'
import Home from 'reicon/icons/Home'
import Image from 'reicon/icons/Image'
import Link from 'reicon/icons/Link'
import LinkOff from 'reicon/icons/LinkOff'
import MoonSleep from 'reicon/icons/MoonSleep'
import MoreH from 'reicon/icons/MoreH'
import Palette from 'reicon/icons/Palette'
import Plus from 'reicon/icons/Plus'
import Refresh from 'reicon/icons/Refresh'
import Repeat from 'reicon/icons/Repeat'
import Scale from 'reicon/icons/Scale'
import Search from 'reicon/icons/Search'
import Settings from 'reicon/icons/Settings'
import Sidebar from 'reicon/icons/Sidebar'
import Sparkles from 'reicon/icons/Sparkles'
import Star from 'reicon/icons/Star'
import Target from 'reicon/icons/Target'
import Trash3 from 'reicon/icons/Trash3'
import Upload from 'reicon/icons/Upload'
import Users from 'reicon/icons/Users'
import Wallet from 'reicon/icons/Wallet'
import X from 'reicon/icons/X'

export const icons = {
  arrowLeft: ArrowLeft,
  arrowUpRight: ArrowUpRight,
  book: BookOpen,
  briefcase: Briefcase,
  calendar: Calendar,
  calendarEdit: CalendarEdit,
  chart: ChartTrend,
  check: Check,
  chevronDown: ChevronDown,
  chevronRight: ChevronRight,
  clipboard: ClipboardText,
  clock: Clock,
  download: Download,
  dumbbells: Dumbbells,
  edit: Edit2,
  flag: Flag,
  health: HeartPulse,
  home: Home,
  image: Image,
  link: Link,
  linkOff: LinkOff,
  moon: MoonSleep,
  more: MoreH,
  palette: Palette,
  plus: Plus,
  refresh: Refresh,
  repeat: Repeat,
  scale: Scale,
  search: Search,
  settings: Settings,
  sidebar: Sidebar,
  sparkles: Sparkles,
  star: Star,
  target: Target,
  trash: Trash3,
  upload: Upload,
  users: Users,
  wallet: Wallet,
  x: X,
} as const

export type IconName = keyof typeof icons
