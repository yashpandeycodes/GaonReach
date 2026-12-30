"use client";

import { useEffect } from "react";
import { ErrorState } from "@/components/ui/error-state";

export default function GlobalError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  useEffect(() => {
    console.error("GaonReach route error:", error);
  }, [error]);

  return (
    <div className="py-12">
      <ErrorState
        title="Something went wrong in the workspace"
        message={
          error.message ||
          "An unexpected error occurred while rendering this view."
        }
        onRetry={reset}
        retryLabel="Reload view"
      />
    </div>
  );
}
