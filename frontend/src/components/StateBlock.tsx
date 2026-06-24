import { AlertTriangle, Loader2, Search } from "lucide-react";

interface StateBlockProps {
  title: string;
  message: string;
}

export function LoadingState({ title = "Loading", message }: Partial<StateBlockProps>) {
  return (
    <div className="state-block">
      <Loader2 className="spin" size={22} />
      <div>
        <strong>{title}</strong>
        <span>{message ?? "Fetching the latest stored research data."}</span>
      </div>
    </div>
  );
}

export function EmptyState({ title, message }: StateBlockProps) {
  return (
    <div className="state-block">
      <Search size={22} />
      <div>
        <strong>{title}</strong>
        <span>{message}</span>
      </div>
    </div>
  );
}

export function ErrorState({ title = "Something needs attention", message }: Partial<StateBlockProps>) {
  return (
    <div className="state-block error">
      <AlertTriangle size={22} />
      <div>
        <strong>{title}</strong>
        <span>{message ?? "The backend did not return usable data."}</span>
      </div>
    </div>
  );
}
