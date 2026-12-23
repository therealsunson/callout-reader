import { createRoot } from 'react-dom/client'
import { Viewer } from './Viewer'

const data = JSON.parse(document.getElementById('data')!.textContent!)
createRoot(document.getElementById('root')!).render(<Viewer data={data} />)
