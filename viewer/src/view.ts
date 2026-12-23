import type { ViewBox } from 'react-viewbox-panzoom'

/** Where a number is printed: its centre and size, in the drawing's pixels. */
export interface Place {
  x: number
  y: number
  width: number
  height: number
}

/** The smallest view of this shape (width over height) that holds the whole box, with the box in its middle. */
export function frame(box: ViewBox, shape: number): ViewBox {
  const width = Math.max(box.width, box.height * shape)
  const height = width / shape
  return { x: box.x + (box.width - width) / 2, y: box.y + (box.height - height) / 2, width, height }
}

/**
 * Where to move so that every place shows, or null when they already do.
 * It keeps the zoom if it can: jumping in and out makes a drawing hard to follow.
 */
export function viewFor(places: Place[], view: ViewBox, whole: ViewBox): ViewBox | null {
  if (!places.length) return null
  const room = Math.max(...places.map((p) => p.height))
  const left = Math.min(...places.map((p) => p.x - p.width / 2)) - room
  const right = Math.max(...places.map((p) => p.x + p.width / 2)) + room
  const top = Math.min(...places.map((p) => p.y - p.height / 2)) - room
  const bottom = Math.max(...places.map((p) => p.y + p.height / 2)) + room
  if (left >= view.x && right <= view.x + view.width && top >= view.y && bottom <= view.y + view.height) return null

  const needed = frame({ x: left, y: top, width: right - left, height: bottom - top }, view.width / view.height)
  if (needed.width >= whole.width) return whole
  const grow = Math.max(view.width, needed.width) / needed.width
  const width = needed.width * grow
  const height = needed.height * grow
  return { x: (left + right - width) / 2, y: (top + bottom - height) / 2, width, height }
}
