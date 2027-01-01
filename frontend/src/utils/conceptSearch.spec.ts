import { describe, expect, it } from 'vitest'
import type { Concept } from '../types'
import { matchesConcept } from './conceptSearch'

const concept = (name: string, ...aliases: string[]) =>
  ({ name, aliases: aliases.map((alias, id) => ({ id, name: alias, order: id })) }) as Concept

const ai = concept('人工智慧', 'AI', 'Artificial Intelligence')
const metafiction = concept('後設', 'Metafiction')

describe('matchesConcept', () => {
  it('finds concepts by name or alias, ignoring case', () => {
    expect(matchesConcept(ai, '智慧')).toBe(true)
    expect(matchesConcept(ai, 'ai')).toBe(true)
    expect(matchesConcept(ai, 'intel')).toBe(true)
  })

  it('does not match Latin text in the middle of a word', () => {
    expect(matchesConcept(metafiction, 'ET')).toBe(false)
    expect(matchesConcept(metafiction, 'meta')).toBe(true)
  })

  it('matches everything when the search is empty', () => {
    expect(matchesConcept(metafiction, ' ')).toBe(true)
  })
})
