import { Link } from 'react-router-dom';
import { Brand } from '../components/UI.jsx';
export default function NotFoundPage() {
  return <main className="empty"><Brand /><h1>Page not found</h1><Link to="/">Return to workspace</Link></main>;
}
