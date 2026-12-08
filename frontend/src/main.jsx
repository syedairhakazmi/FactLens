import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import './lens-room.css'
import './shared-workspace.css'
import App from './App.jsx'

createRoot(document.getElementById('root')).render(
  <StrictMode>
    <App />
  </StrictMode>,
)