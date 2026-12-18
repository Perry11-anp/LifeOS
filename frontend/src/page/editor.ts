import { Extension, Node } from '@tiptap/core'
import type { Editor, Range } from '@tiptap/core'
import { Details, DetailsContent, DetailsSummary } from '@tiptap/extension-details'
import Heading from '@tiptap/extension-heading'
import Image from '@tiptap/extension-image'
import { TaskItem, TaskList } from '@tiptap/extension-list'
import { Placeholder } from '@tiptap/extensions'
import { Plugin, PluginKey } from '@tiptap/pm/state'
import type { EditorState } from '@tiptap/pm/state'
import StarterKit from '@tiptap/starter-kit'
import { imageAddress } from './pages'

// The page title is the h1, so the body's three heading levels are h2 to h4.
const BodyHeading = Heading.extend({
  parseHTML: () => [2, 3, 4].map((tag) => ({ tag: `h${tag}`, attrs: { level: tag - 1 } })),
  renderHTML: ({ node, HTMLAttributes }) => [`h${node.attrs.level + 1}`, HTMLAttributes, 0],
}).configure({ levels: [1, 2, 3] })

const Callout = Node.create({
  name: 'callout',
  group: 'block',
  content: 'block+',
  defining: true,
  addAttributes: () => ({ emoji: { default: '💡' }, color: { default: 'gray' } }),
  parseHTML: () => [{
    tag: 'aside[data-callout]',
    getAttrs: (element) => ({ emoji: element.dataset.emoji ?? '💡', color: element.dataset.color ?? 'gray' }),
  }],
  renderHTML: ({ node }) => [
    'aside', { 'data-callout': '', 'data-emoji': node.attrs.emoji, 'data-color': node.attrs.color, class: 'callout' },
    ['span', { class: 'callout-emoji', contenteditable: 'false', 'aria-hidden': 'true' }, node.attrs.emoji],
    ['div', { class: 'callout-content' }, 0],
  ],
})

// Images are page attachments only; pasted pictures from elsewhere are uploaded instead of linked.
const PageImage = Image.extend({
  parseHTML: () => [{ tag: 'img[src^="/api/attachments/"]' }],
  addNodeView: () => ({ node }) => {
    const image = document.createElement('img')
    image.alt = node.attrs.alt ?? ''
    imageAddress(node.attrs.src).then((address) => { image.src = address }, () => image.classList.add('image-failed'))
    return { dom: image }
  },
})

export interface BlockChoice {
  label: string
  hint: string
  keywords: string
  run: (editor: Editor, range: Range) => void
}

export const blockChoices: BlockChoice[] = [
  { label: '正文', hint: '普通段落', keywords: 'text paragraph zw zhengwen', run: (e, r) => e.chain().focus().deleteRange(r).setParagraph().run() },
  ...([1, 2, 3] as const).map((level) => ({
    label: `标题 ${level}`, hint: ['大标题', '中标题', '小标题'][level - 1], keywords: `h${level} heading bt biaoti`,
    run: (e: Editor, r: Range) => e.chain().focus().deleteRange(r).setHeading({ level }).run(),
  })),
  { label: '无序列表', hint: '输入「- 」', keywords: 'bullet list lb liebiao', run: (e, r) => e.chain().focus().deleteRange(r).toggleBulletList().run() },
  { label: '有序列表', hint: '输入「1. 」', keywords: 'ordered number list yx', run: (e, r) => e.chain().focus().deleteRange(r).toggleOrderedList().run() },
  { label: '待办清单', hint: '输入「[] 」', keywords: 'todo task checkbox db daiban', run: (e, r) => e.chain().focus().deleteRange(r).toggleTaskList().run() },
  { label: '引用', hint: '输入「> 」', keywords: 'quote blockquote yy yinyong', run: (e, r) => e.chain().focus().deleteRange(r).toggleBlockquote().run() },
  { label: '提示框', hint: '带图标的提示', keywords: 'callout tsk tishi', run: (e, r) => e.chain().focus().deleteRange(r).wrapIn('callout').run() },
  { label: '折叠块', hint: '可展开收起', keywords: 'toggle details zd zhedie', run: (e, r) => e.chain().focus().deleteRange(r).setDetails().run() },
  { label: '分隔线', hint: '输入「---」', keywords: 'divider hr line fgx fenge', run: (e, r) => e.chain().focus().deleteRange(r).setHorizontalRule().run() },
  { label: '代码', hint: '输入「```」', keywords: 'code dm daima', run: (e, r) => e.chain().focus().deleteRange(r).toggleCodeBlock().run() },
]

export interface SlashState {
  active: boolean
  from: number
  query: string
}

export const slashKey = new PluginKey<SlashState>('slash')
const closed: SlashState = { active: false, from: 0, query: '' }
// A Chinese keyboard types 、 for the / key.
const triggers = ['/', '、']

/** Typing "/" at the start of a line or after a space opens the block menu; the text after it filters the menu.
 * The menu itself is drawn by RichText.vue, which receives each state and handles the keys while it is open. */
export function SlashMenu(onKey: (event: KeyboardEvent) => boolean) {
  return Extension.create({
    name: 'slashMenu',
    addProseMirrorPlugins: () => [new Plugin<SlashState>({
      key: slashKey,
      state: {
        init: () => closed,
        apply(transaction, previous, _, state: EditorState) {
          const opened = transaction.getMeta(slashKey) as number | undefined
          const from = opened ?? transaction.mapping.map(previous.from)
          if (opened === undefined && (!previous.active || transaction.getMeta('closeSlash'))) return closed
          const { $from, empty } = state.selection
          const text = state.doc.textBetween(Math.min(from, $from.pos), $from.pos, '\n')
          if (!empty || $from.pos <= from || !triggers.includes(state.doc.textBetween(from, from + 1)) || /\s/.test(text)) {
            return closed
          }
          return { active: true, from, query: text.slice(1) }
        },
      },
      props: {
        handleTextInput(view, from, to, text) {
          if (!triggers.includes(text)) return false
          const before = view.state.doc.textBetween(Math.max(view.state.selection.$from.start(), from - 1), from)
          if (before && !/\s/.test(before)) return false
          view.dispatch(view.state.tr.insertText(text, from, to).setMeta(slashKey, from))
          return true
        },
        handleKeyDown: (view, event) => Boolean(slashKey.getState(view.state)?.active) && onKey(event),
      },
    })],
  })
}

export function editorExtensions(onSlashKey: (event: KeyboardEvent) => boolean) {
  return [
    StarterKit.configure({
      heading: false,
      link: { openOnClick: true, autolink: true, isAllowedUri: (url) => /^(https?:|mailto:|tel:|#|\/)/i.test(url) },
    }),
    BodyHeading,
    TaskList,
    TaskItem.configure({
      nested: true,
      a11y: { checkboxLabel: (node, checked) => `${checked ? '已完成' : '未完成'}：${node.textContent || '空白待办'}` },
    }),
    Details.configure({
      renderToggleButton: ({ element, isOpen }) => element.setAttribute('aria-label', isOpen ? '收起折叠块' : '展开折叠块'),
    }),
    DetailsSummary,
    DetailsContent,
    Callout,
    PageImage,
    Placeholder.configure({
      placeholder: ({ editor, node }) => node.type.name === 'heading' ? `标题 ${node.attrs.level}`
        : editor.isEmpty ? '写点什么，或输入「/」插入标题、清单、图片…' : '输入「/」插入内容',
      showOnlyCurrent: true,
    }),
    SlashMenu(onSlashKey),
  ]
}
