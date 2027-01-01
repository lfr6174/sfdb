import type { Concept } from '../types'

/**
 * Whether a concept's name or any alias matches the search text.
 * Latin text matches only at the start of a word, so "ET" does not find
 * "Metafiction"; Chinese has no word breaks, so it matches anywhere.
 */
export function matchesConcept(concept: Concept, search: string): boolean {
  const query = search.trim().toLowerCase()
  const names = [concept.name, ...(concept.aliases ?? []).map((alias) => alias.name)]

  return names.some((name) => {
    const text = name.toLowerCase()
    if (!/^[a-z0-9]/.test(query)) return text.includes(query)
    // Separators become spaces so "post-apocalyptic" also matches "apocalyptic".
    return ` ${text.replace(/[^a-z0-9]/g, ' ')}`.includes(` ${query.replace(/[^a-z0-9]/g, ' ')}`)
  })
}
