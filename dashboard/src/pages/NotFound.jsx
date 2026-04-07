import { useNavigate } from 'react-router-dom'

export default function NotFound() {
  const navigate = useNavigate()

  return (
    <div className="flex items-center justify-center h-[60vh]">
      <div className="text-center">
        <div className="text-8xl font-black bg-gradient-to-r from-violet-500/20 to-cyan-500/20 bg-clip-text text-transparent mb-4">404</div>
        <h2 className="text-xl font-bold text-white mb-2">Page not found</h2>
        <p className="text-sm text-gray-600 mb-6">The page you're looking for doesn't exist or has been moved.</p>
        <button onClick={() => navigate('/')} className="btn-glow">Back to Dashboard</button>
      </div>
    </div>
  )
}
