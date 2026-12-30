import { LoadingState } from "@/components/ui/loading-state";

export default function GlobalLoading() {
  return (
    <div className="space-y-6">
      <LoadingState
        variant="card"
        label="Loading GaonReach workspace..."
        description="Preparing layout and module configuration."
      />
      <div className="grid gap-4 md:grid-cols-3">
        <LoadingState variant="skeleton" label="Loading module 1" />
        <LoadingState variant="skeleton" label="Loading module 2" />
        <LoadingState variant="skeleton" label="Loading module 3" />
      </div>
    </div>
  );
}
