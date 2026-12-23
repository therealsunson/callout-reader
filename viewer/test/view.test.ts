import { describe, expect, it } from 'vitest'
import { frame, viewFor } from '../src/view'

const place = (x: number, y: number) => ({ x, y, width: 20, height: 24 })

describe('frame', () => {
  it('widens a tall box to a wide window, and keeps it in the middle', () => {
    expect(frame({ x: 0, y: 0, width: 100, height: 200 }, 2)).toEqual({ x: -150, y: 0, width: 400, height: 200 })
  })
  it('heightens a wide box to a tall window', () => {
    expect(frame({ x: 0, y: 0, width: 200, height: 50 }, 1)).toEqual({ x: 0, y: -75, width: 200, height: 200 })
  })
})

describe('viewFor', () => {
  const whole = { x: 0, y: 0, width: 1000, height: 1000 }
  const zoomed = { x: 0, y: 0, width: 300, height: 300 }

  it('stays put when every place already shows', () => {
    expect(viewFor([place(100, 100), place(200, 200)], zoomed, whole)).toBeNull()
  })
  it('moves to a place out of sight without changing the zoom', () => {
    expect(viewFor([place(700, 500)], zoomed, whole)).toEqual({ x: 550, y: 350, width: 300, height: 300 })
  })
  it('counts a place cut by the edge as out of sight', () => {
    expect(viewFor([place(298, 100)], zoomed, whole)).not.toBeNull()
  })
  it('zooms out just enough for places far apart', () => {
    const view = viewFor([place(100, 100), place(600, 100)], zoomed, whole)!
    expect(view.width).toBeGreaterThan(520)
    expect(view.width).toBeLessThan(700)
    expect(view.x).toBeLessThan(90)
    expect(view.x + view.width).toBeGreaterThan(610)
  })
  it('never needs more than the whole drawing', () => {
    expect(viewFor([place(20, 20), place(980, 980)], zoomed, whole)).toEqual(whole)
  })
})
