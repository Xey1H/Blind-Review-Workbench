import {nextTick, onBeforeUnmount, watch} from 'vue'

const focusable = 'button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex]:not([tabindex="-1"])'

/** Keep keyboard navigation inside an open dialog, then return to its trigger. */
export function useOverlayFocus(open: () => boolean, selector: string, close: () => void) {
  let trigger: HTMLElement | null = null
  let active = false
  const root = () => document.querySelector<HTMLElement>(selector)
  const controls = () => Array.from(root()?.querySelectorAll<HTMLElement>(focusable) || []).filter(el => el.getClientRects().length > 0)
  function keydown(event: KeyboardEvent) {
    if (!active || event.isComposing) return
    if (event.key === 'Escape') {
      event.preventDefault()
      event.stopPropagation()
      close()
    } else if (event.key === 'Tab') {
      const items = controls(), first = items[0], last = items[items.length - 1]
      const current = document.activeElement
      if (!first) { event.preventDefault(); return }
      if (!root()?.contains(current) || (event.shiftKey && current === first) || (!event.shiftKey && current === last)) {
        event.preventDefault()
        ;(event.shiftKey ? last : first)?.focus()
      }
    }
  }
  watch(open, async visible => {
    active = visible
    if (visible) {
      trigger = document.activeElement instanceof HTMLElement ? document.activeElement : null
      document.addEventListener('keydown', keydown, true)
      await nextTick()
      if (!open()) return
      const input = root()?.querySelector<HTMLElement>('[autofocus]:not(:disabled)')
      ;(input || controls()[0])?.focus({preventScroll: true})
    } else {
      document.removeEventListener('keydown', keydown, true)
      if (trigger?.isConnected) trigger.focus({preventScroll: true})
      trigger = null
    }
  }, {flush: 'post'})
  onBeforeUnmount(() => document.removeEventListener('keydown', keydown, true))
}
