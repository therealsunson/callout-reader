import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react'
import { usePanZoomViewBox, type ViewBox } from 'react-viewbox-panzoom'
import { frame, viewFor, type Place } from './view'

export interface Data {
  title: string
  /** The drawing, as a data: address, so the page is one file. */
  image: string
  width: number
  height: number
  columns: string[]
  itemColumn: number
  rows: { item: string; cells: string[] }[]
  /** Every place each item number is printed. An item that was not found is not in it. */
  places: Record<string, Place[]>
}

const calm = () => window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ?? true

export function Viewer({ data }: { data: Data }) {
  const [lit, setLit] = useState<string | null>(null)
  const items = useMemo(() => [...new Set(data.rows.map((row) => row.item).filter(Boolean))], [data])
  const found = items.filter((item) => data.places[item]).length
  const list = useRef<HTMLTableSectionElement>(null)

  useEffect(() => {
    const clear = (e: globalThis.KeyboardEvent) => e.key === 'Escape' && setLit(null)
    document.addEventListener('keydown', clear)
    return () => document.removeEventListener('keydown', clear)
  }, [])

  const pickOnDrawing = useCallback((item: string | null) => {
    setLit(item)
    const row = [...(list.current?.rows ?? [])].find((r) => r.dataset.item === item)
    row?.scrollIntoView({ block: 'nearest', behavior: calm() ? 'auto' : 'smooth' })
  }, [])

  return (
    <div className="page">
      <header>
        <h1>{data.title}</h1>
        <p>
          {found === items.length
            ? `All ${found} parts found on the drawing`
            : `${found} of ${items.length} parts found on the drawing`}
        </p>
      </header>
      <Drawing data={data} lit={lit} onPick={pickOnDrawing} />
      <PartsTable data={data} lit={lit} onPick={setLit} body={list} />
    </div>
  )
}

function Drawing({ data, lit, onPick }: { data: Data; lit: string | null; onPick: (item: string | null) => void }) {
  const paper = useMemo(() => ({ x: 0, y: 0, width: data.width, height: data.height }), [data])
  const [shape, setShape] = useState(data.width / data.height)
  const whole = useMemo(() => frame(paper, shape), [paper, shape])
  const pz = usePanZoomViewBox({ initial: whole, minZoom: 0.8, maxZoom: 12 })
  const { containerRef, setViewBox } = pz
  const view = useRef(pz.viewBox)
  view.current = pz.viewBox

  // The view has to have the window's shape, or the wheel would zoom beside the pointer.
  useLayoutEffect(() => {
    const box = containerRef.current
    if (!box) return
    let first = true
    const fit = () => {
      if (!box.clientWidth || !box.clientHeight) return
      const now = box.clientWidth / box.clientHeight
      setShape(now)
      const { x, y, width, height } = view.current
      setViewBox(first ? frame(paper, now) : { x, y: y + (height - width / now) / 2, width, height: width / now })
      first = false
    }
    fit()
    if (typeof ResizeObserver === 'undefined') return
    const watch = new ResizeObserver(fit)
    watch.observe(box)
    return () => watch.disconnect()
  }, [containerRef, paper, setViewBox])

  const glide = useGlide(view, setViewBox)
  useEffect(() => {
    const to = lit ? viewFor(data.places[lit] ?? [], view.current, whole) : null
    if (to) glide(to)
    // Only a new part moves the view. Zooming and dragging are yours.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [lit])

  const press = useRef<{ x: number; y: number } | null>(null)
  const down = (e: PointerEvent) => {
    press.current = e.button === 0 ? { x: e.clientX, y: e.clientY } : null
  }
  const up = (e: PointerEvent) => {
    const from = press.current
    press.current = null
    if (!from || Math.hypot(e.clientX - from.x, e.clientY - from.y) > 6) return // a drag, not a press
    const item = (e.target as Element).closest('[data-place]')?.getAttribute('data-place') ?? null
    onPick(item === lit ? null : item)
  }

  return (
    <section className="sheet" aria-label="Drawing">
      <div ref={containerRef} className="drawing" data-dragging={pz.isPanning || undefined} onPointerDown={down} onPointerUp={up}>
        <svg viewBox={pz.viewBoxString} role="img" aria-label={data.title}>
          <image href={data.image} width={data.width} height={data.height} />
          {Object.entries(data.places).flatMap(([item, places]) =>
            places.map((place, i) => <Number key={`${item}-${i}`} item={item} place={place} lit={item === lit} />),
          )}
        </svg>
      </div>
      <div className="tools">
        <button type="button" onClick={() => pz.zoomBy(1.4)} aria-label="Zoom in">+</button>
        <button type="button" onClick={() => pz.zoomBy(1 / 1.4)} aria-label="Zoom out">−</button>
        <button type="button" onClick={() => glide(whole)}>Whole drawing</button>
      </div>
    </section>
  )
}

/** The mark round a printed number. The parts list is the way in for the keyboard, so these are for the pointer. */
function Number({ item, place, lit }: { item: string; place: Place; lit: boolean }) {
  const height = place.height * 1.9
  const width = Math.max(height, place.width + place.height * 1.1)
  const box = { x: place.x - width / 2, y: place.y - height / 2, width, height, rx: height / 2 }
  return (
    <g data-place={item} data-lit={lit || undefined} aria-hidden="true">
      {lit && <rect {...box} className="ping" style={{ transformOrigin: `${place.x}px ${place.y}px` }} />}
      <rect {...box} className="mark" />
    </g>
  )
}

function PartsTable({ data, lit, onPick, body }: {
  data: Data
  lit: string | null
  onPick: (item: string | null) => void
  body: React.RefObject<HTMLTableSectionElement | null>
}) {
  const others = data.columns.map((_, i) => i).filter((i) => i !== data.itemColumn)
  const toggle = (item: string) => onPick(item === lit ? null : item)

  const walk = (e: KeyboardEvent) => {
    const step = { ArrowDown: 1, ArrowUp: -1 }[e.key]
    if (!step) return
    e.preventDefault()
    const buttons = [...(body.current?.querySelectorAll('button') ?? [])]
    const next = buttons[buttons.indexOf(document.activeElement as HTMLButtonElement) + step]
    if (!next) return
    next.focus()
    onPick(next.closest('tr')!.dataset.item!)
  }

  return (
    <section className="list" aria-label="Parts list">
      <table>
        <thead>
          <tr>
            <th scope="col">{data.columns[data.itemColumn] || 'Item'}</th>
            {others.map((i) => <th scope="col" key={i}>{data.columns[i]}</th>)}
          </tr>
        </thead>
        <tbody ref={body} onKeyDown={walk}>
          {data.rows.map(({ item, cells }, row) => {
            const places = data.places[item]
            const name = others.map((i) => cells[i]).filter(Boolean).join(', ')
            return (
              <tr key={row} data-item={item} data-lit={(item && item === lit) || undefined} data-found={!!places || undefined}
                onClick={places && (() => toggle(item))}>
                <th scope="row">
                  {places ? (
                    <button type="button" aria-pressed={item === lit} aria-label={`Item ${item}: ${name}`}
                      onClick={(e) => { e.stopPropagation(); toggle(item) }}>{item}</button>
                  ) : <span>{item}</span>}
                </th>
                {others.map((i, at) => (
                  <td key={i} data-whole={oneWord(cells[i]) || undefined}>
                    {cells[i]}
                    {at === 0 && item && !places && <small>Not found on the drawing</small>}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </section>
  )
}

/** A part number, which stays on one line: "50-4-18-17-7" broken after a dash reads as two. */
const oneWord = (cell = '') => /^\S{1,24}$/.test(cell.trim())

/** Move the view there in a quarter of a second, or at once for someone who asked for less motion. */
function useGlide(view: React.RefObject<ViewBox>, setViewBox: (vb: ViewBox) => void) {
  const running = useRef(0)
  useEffect(() => () => cancelAnimationFrame(running.current), [])
  return useCallback((to: ViewBox) => {
    cancelAnimationFrame(running.current)
    if (calm()) return setViewBox(to)
    const from = view.current
    const start = performance.now()
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / 250)
      const ease = 1 - (1 - t) ** 3
      const mix = (a: number, b: number) => a + (b - a) * ease
      setViewBox({ x: mix(from.x, to.x), y: mix(from.y, to.y), width: mix(from.width, to.width), height: mix(from.height, to.height) })
      if (t < 1) running.current = requestAnimationFrame(step)
    }
    running.current = requestAnimationFrame(step)
  }, [setViewBox, view])
}
