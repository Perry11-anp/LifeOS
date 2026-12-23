// Choices kept in this browser or desktop app: appearance, language, sidebar. Every one works without storage too,
// it just lasts for this visit only.

export function readStored(key: string) {
  try {
    return window.localStorage.getItem(key)
  } catch {
    return null
  }
}

/** Stores a choice; `null`, a default, is stored as no entry. */
export function store(key: string, value: string | null) {
  try {
    if (value === null) window.localStorage.removeItem(key)
    else window.localStorage.setItem(key, value)
  } catch {
    // Private windows and full storage: the choice still applies to this visit.
  }
}
