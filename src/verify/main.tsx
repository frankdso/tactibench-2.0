import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import '../index.css'
import './verify.css'
import Verify from './Verify'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Verify />
  </StrictMode>,
)
