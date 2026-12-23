import { cleanup, fireEvent, render, screen, within } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { Viewer, type Data } from '../src/Viewer'

const data: Data = {
  title: 'Figure 12. Axle',
  image: 'data:image/png;base64,AAAA',
  width: 1000,
  height: 800,
  columns: ['Part Number', 'Item', 'Description'],
  itemColumn: 1,
  rows: [
    { item: '1', cells: ['A-100', '1', 'Bolt'] },
    { item: '2', cells: ['A-200', '2', 'Washer <b>flat</b>'] },
    { item: '9', cells: ['A-900', '9', 'Seal'] },
    { item: '', cells: ['A-950', '', 'Gasket kit'] },
  ],
  places: {
    '1': [{ x: 100, y: 100, width: 20, height: 24 }],
    '2': [{ x: 300, y: 300, width: 20, height: 24 }, { x: 700, y: 500, width: 20, height: 24 }],
  },
}
const button = (item: string) => screen.getByRole('button', { name: new RegExp(`^Item ${item}\\b`) })
const lit = () => [...document.querySelectorAll('[data-place][data-lit]')].map((g) => g.getAttribute('data-place'))
const tap = (target: Element, moved = 0) => {
  fireEvent.pointerDown(target, { clientX: 10, clientY: 10, button: 0 })
  fireEvent.pointerUp(target, { clientX: 10 + moved, clientY: 10, button: 0 })
}

beforeEach(() => {
  Element.prototype.scrollIntoView = vi.fn()
  render(<Viewer data={data} />)
})
afterEach(cleanup)

describe('the page', () => {
  it('says how many parts were found, and which were not', () => {
    expect(screen.getByText('2 of 3 parts found on the drawing')).toBeTruthy()
    const seal = screen.getByText('Seal').closest('tr')!
    expect(within(seal).getByText('Not found on the drawing')).toBeTruthy()
    expect(within(seal).queryByRole('button')).toBeNull()
  })
  it('draws every place a number is printed', () => {
    expect(document.querySelectorAll('[data-place="1"]').length).toBe(1)
    expect(document.querySelectorAll('[data-place="2"]').length).toBe(2)
  })
  it('lights every place of the part you press, and only those', () => {
    fireEvent.click(button('2'))
    expect(lit()).toEqual(['2', '2'])
    expect(button('2').getAttribute('aria-pressed')).toBe('true')
    fireEvent.click(button('1'))
    expect(lit()).toEqual(['1'])
    expect(button('2').getAttribute('aria-pressed')).toBe('false')
  })
  it('lets you press anywhere on the row', () => {
    fireEvent.click(screen.getByText('Bolt'))
    expect(lit()).toEqual(['1'])
  })
  it('turns the light off when you press the same part again', () => {
    fireEvent.click(button('1'))
    fireEvent.click(button('1'))
    expect(lit()).toEqual([])
  })
  it('shows the part of the number you press on the drawing', () => {
    tap(document.querySelectorAll('[data-place="2"]')[1]!)
    expect(button('2').getAttribute('aria-pressed')).toBe('true')
    expect(Element.prototype.scrollIntoView).toHaveBeenCalled()
  })
  it('does not take a drag that ends on a number for a press', () => {
    tap(document.querySelector('[data-place="1"]')!, 40)
    expect(lit()).toEqual([])
  })
  it('clears with Escape', () => {
    fireEvent.click(button('1'))
    fireEvent.keyDown(document.body, { key: 'Escape' })
    expect(lit()).toEqual([])
  })
  it('walks the found parts with the arrow keys', () => {
    button('1').focus()
    fireEvent.keyDown(button('1'), { key: 'ArrowDown' })
    expect(lit()).toEqual(['2', '2'])
    expect(document.activeElement).toBe(button('2'))
    fireEvent.keyDown(button('2'), { key: 'ArrowDown' })
    expect(document.activeElement).toBe(button('2'))
    fireEvent.keyDown(button('2'), { key: 'ArrowUp' })
    expect(lit()).toEqual(['1'])
  })
  it('never breaks a part number in two', () => {
    const kept = (text: string) => screen.getByText(text).closest('td')!.hasAttribute('data-whole')
    expect(kept('A-100')).toBe(true)
    expect(kept('Gasket kit')).toBe(false)
  })
  it('shows the list as text, never as markup', () => {
    expect(screen.getByText('Washer <b>flat</b>')).toBeTruthy()
    expect(document.querySelector('td b')).toBeNull()
  })
  it('puts the item number first, whatever column it came in', () => {
    const heads = screen.getAllByRole('columnheader').map((h) => h.textContent)
    expect(heads).toEqual(['Item', 'Part Number', 'Description'])
  })
})
