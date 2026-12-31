import { CircleAlert } from 'lucide-react';

export default function Message({ children, danger = false }) {
  return children ? <div className={'message' + (danger ? ' danger' : '')} role={danger ? 'alert' : 'status'}>
    <CircleAlert size={17} /><div>{children}</div>
  </div> : null;
}
