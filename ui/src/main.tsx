import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App.tsx'
import { ApplicationContext } from './lib/application-client'
import { nativeDesktopTransport } from './lib/native-desktop'
import './product.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ApplicationContext.Provider value={nativeDesktopTransport}>
      <App />
    </ApplicationContext.Provider>
  </StrictMode>,
)
